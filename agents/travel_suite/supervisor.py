import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from agents.travel_suite.tools import (
    calculate_subagent_commission,
    generate_sef_invoice_draft,
    generate_travel_voucher,
    audit_passenger_installments,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=ROOT_DIR / ".env", override=True)

SUPERVISOR_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemma-4-31b-it",
]

class NewSubAgentSpec(BaseModel):
    agent_code: str = Field(description="Jedinstveni snake_case kod novog pod-agenta, npr. installment_tracker")
    display_name: str = Field(description="Naziv pod-agenta na srpskom, npr. Kontrolor rata putnika")
    system_instruction: str = Field(description="Detaljno uputstvo šta ovaj pod-agent radi za turističku agenciju")

class SupervisorDecision(BaseModel):
    reply: str = Field(description="Direktan, konkretan odgovor vlasniku agencije na srpskom jeziku")
    create_subagent: Optional[NewSubAgentSpec] = Field(
        default=None,
        description="Popuni SAMO ako korisnik traži da kreiraš/dodaš novog pod-agenta u njegovu aplikaciju."
    )
    run_tools_on_latest_record: bool = Field(
        default=False,
        description="Postavi na True ako korisnik traži obračun provizije, SEF fakturu ili vaučer."
    )
    run_installment_audit: bool = Field(
        default=False,
        description="Postavi na True ako korisnik pita za rate putnika, dugovanja, avanse ili ko kasni sa uplatom."
    )
    commission_rate: float = Field(
        default=12.0,
        description="Stopa provizije u procentima ako je korisnik pomenuo (podrazumevano 12.0)."
    )

def run_record_workflow(
    company_name: str,
    pib: str | None,
    record_data: Dict[str, Any],
    commission_rate: float = 12.0
) -> Dict[str, Any]:
    return {
        "commission_report": calculate_subagent_commission(record_data, commission_rate),
        "sef_invoice_draft": generate_sef_invoice_draft(company_name, pib, record_data, commission_rate),
        "travel_voucher_text": generate_travel_voucher(company_name, record_data),
    }

def ask_supervisor(
    company_name: str,
    pib: str | None,
    blueprint_dict: Dict[str, Any],
    records: List[Dict[str, Any]],
    passenger_records: List[Dict[str, Any]],
    user_message: str
) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=15_000),
    )

    system_prompt = f"""
Ti si Super-Agent (Direktor operacija) za turističku agenciju "{company_name}".
Tvoj zadatak je da pomažeš vlasniku agencije, koordiniraš postojeće sub-agente, kontrolišeš rate putnika i po potrebi kreiraš nove sub-agente.

Aktivni sub-agenti:
{blueprint_dict.get("enabled_agents", [])}

Aranžmani u bazi:
{records[:8]}

Putnici i uplate u bazi:
{passenger_records[:10]}

Pravila:
1. Ako vlasnik traži da dodaš novog pod-agenta, popuni `create_subagent` sa jasnim srpskim nazivom i instrukcijom.
2. Ako vlasnik pita za dugovanja, rate, avanse ili rokove plaćanja putnika, postavi `run_installment_audit = True`.
3. Ako vlasnik traži obračun provizije, SEF fakturu ili vaučer, postavi `run_tools_on_latest_record = True`.
4. Odgovaraj konkretno i poslovno na srpskom jeziku.
"""

    decision: Optional[SupervisorDecision] = None
    for model_name in SUPERVISOR_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=SupervisorDecision,
                    temperature=0.2,
                ),
            )
            decision = SupervisorDecision.model_validate_json(response.text)
            break
        except Exception:
            continue

    if decision is None:
        msg_lower = user_message.lower()
        wants_agent = "agent" in msg_lower or "napravi" in msg_lower or "dodaj" in msg_lower
        wants_audit = "rat" in msg_lower or "dug" in msg_lower or "putni" in msg_lower or "uplat" in msg_lower
        decision = SupervisorDecision(
            reply="Izvršio sam proveru u bazi tvoje turističke agencije.",
            create_subagent=NewSubAgentSpec(
                agent_code="custom_travel_assistant",
                display_name="Kontrolor Rata i Rezervacija",
                system_instruction=f"Prati uplate i rokove putnika za {company_name}: {user_message}"
            ) if wants_agent else None,
            run_tools_on_latest_record=("proviz" in msg_lower or "sef" in msg_lower or "vaučer" in msg_lower),
            run_installment_audit=wants_audit,
            commission_rate=12.0
        )

    workflow_output = None
    if decision.run_tools_on_latest_record:
        target_rec = passenger_records[0] if passenger_records else (records[0] if records else None)
        if target_rec:
            workflow_output = run_record_workflow(
                company_name=company_name,
                pib=pib,
                record_data=target_rec,
                commission_rate=decision.commission_rate
            )

    installment_audit = None
    if decision.run_installment_audit:
        installment_audit = audit_passenger_installments(passenger_records)

    return {
        "reply": decision.reply,
        "new_subagent": decision.create_subagent.model_dump() if decision.create_subagent else None,
        "workflow_output": workflow_output,
        "installment_audit": installment_audit,
    }
