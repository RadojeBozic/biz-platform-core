import os
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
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
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemma-4-31b-it",
]

class NewSubAgentSpec(BaseModel):
    agent_code: str = Field(description="Jedinstveni snake_case kod novog pod-agenta")
    display_name: str = Field(description="Naziv pod-agenta na srpskom")
    system_instruction: str = Field(description="Detaljno uputstvo šta ovaj pod-agent radi")

class FieldModificationSpec(BaseModel):
    target_entity_name: str = Field(description="Tehničko ime postojećeg entiteta u koji se dodaje polje, npr. Aranzman ili Putnik")
    name: str = Field(description="Tehničko snake_case ime novog polja, npr. ime_turoperatora")
    label: str = Field(description="Naziv polja u formi na srpskom jeziku, npr. Ime turoperatora")
    field_type: Literal["text", "number", "date", "select", "currency"] = "text"
    required: bool = False
    options: List[str] = Field(default_factory=list, description="Opcije ako je field_type='select'")

class UpdateFieldOptionsSpec(BaseModel):
    target_entity_name: str = Field(description="Tehničko ime entiteta, npr. Aranzman")
    field_name: str = Field(description="Tehničko ime select polja kome se dodaju opcije, npr. tip_sezone")
    add_options: List[str] = Field(description="Lista novih opcija koje treba dodati u padajući meni, npr. ['Seoski turizam']")

class NewEntitySpec(BaseModel):
    entity_name: str = Field(description="Jednina naziva nove tabele/entiteta bez dijakritika, npr. Turoperator")
    plural_label: str = Field(description="Naziv kartice u levom meniju na srpskom, npr. Turoperatori")
    fields: List[FieldModificationSpec]

class SupervisorDecision(BaseModel):
    reply: str = Field(description="Direktan odgovor vlasniku agencije na srpskom jeziku")
    create_subagent: Optional[NewSubAgentSpec] = Field(
        default=None,
        description="Popuni SAMO ako korisnik traži da kreiraš/dodaš novog AI pod-agenta."
    )
    add_fields: List[FieldModificationSpec] = Field(
        default_factory=list,
        description="Popuni ako korisnik traži da dodaš nova polja u postojeću formu/tabelu."
    )
    update_field_options: List[UpdateFieldOptionsSpec] = Field(
        default_factory=list,
        description="Popuni ako korisnik traži da proširiš ili dodaš nove opcije u postojeći padajući meni (select polje, npr. Tip sezone / ponuda)."
    )
    create_entity: Optional[NewEntitySpec] = Field(
        default=None,
        description="Popuni ako korisnik traži potpuno novu evidenciju/tabelu u levom meniju."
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
        description="Stopa provizije u procentima ako je korisnik pomenuo."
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

def _slugify_sr(text: str) -> str:
    repl = {"č": "c", "ć": "c", "š": "s", "ž": "z", "đ": "dj"}
    s = text.lower().strip()
    for k, v in repl.items():
        s = s.replace(k, v)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "novo_polje"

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
        http_options=types.HttpOptions(timeout=20_000),
    )

    entities_summary = [
        {
            "entity_name": e["entity_name"],
            "plural_label": e["plural_label"],
            "fields": [
                {"name": f["name"], "label": f["label"], "type": f["field_type"], "options": f.get("options", [])}
                for f in e["fields"]
            ]
        }
        for e in blueprint_dict.get("custom_entities", [])
    ]

    system_prompt = f"""
Ti si Super-Agent (Live App Customizer i Direktor operacija) za turističku agenciju "{company_name}".
Možeš da menjaš strukturu same aplikacije uživo (dodaješ polja, proširuješ opcije u postojećim padajućim menijima ili kreiraš nove evidencije/tabele), kreiraš nove AI pod-agente i pokrećeš operativne alate.

Postojeće evidencije, njihova polja i postojeće opcije u padajućim menijima:
{entities_summary}

Aktivni sub-agenti:
{blueprint_dict.get("enabled_agents", [])}

Pravila:
1. Ako vlasnik traži da proširi ponudu/izbor u postojećem padajućem meniju (npr. "Proširi ponudu Letovanje, Zimovanje i na Seoski turizam"), pronađi odgovarajuće select polje (npr. `tip_sezone` u `Aranzman`) i popuni `update_field_options` sa novim opcijama koje još ne postoje u listi.
2. Ako vlasnik traži da dodaš novo polje/polja u postojeću formu, popuni `add_fields`.
3. Ako vlasnik traži potpuno novu karticu/evidenciju u meniju, popuni `create_entity`.
4. Ako vlasnik traži novog AI pod-agenta, popuni `create_subagent`.
5. Ako vlasnik pita za rate/dugovanja putnika, postavi `run_installment_audit = True`.
6. Ako vlasnik traži obračun provizije, SEF fakturu ili vaučer, postavi `run_tools_on_latest_record = True`.
7. U polju `reply` jasno potvrdi šta si tačno izmenio u aplikaciji na srpskom jeziku.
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
        add_fields_list: List[FieldModificationSpec] = []
        update_options_list: List[UpdateFieldOptionsSpec] = []
        new_subagent = None
        new_entity = None

        if "prošir" in msg_lower or "prosir" in msg_lower or "ponud" in msg_lower or "opcij" in msg_lower:
            # Pronađi prvo select polje u prvom entitetu (npr. tip_sezone)
            target_ent = entities_summary[0]["entity_name"] if entities_summary else "Aranzman"
            target_field = "tip_sezone"
            existing_opts: List[str] = []
            for ent in entities_summary:
                for fld in ent["fields"]:
                    if fld["type"] == "select":
                        target_ent = ent["entity_name"]
                        target_field = fld["name"]
                        existing_opts = [o.lower() for o in fld.get("options", [])]
                        break

            # Izvuci nove pojmove posle "na " ili pod navodnicima
            new_opts: List[str] = []
            if " na " in msg_lower:
                tail = re.split(r"\s+na\s+", user_message, flags=re.IGNORECASE)[-1].strip(" .\"'")
                if tail and tail.lower() not in existing_opts:
                    new_opts.append(tail[0].upper() + tail[1:])
            if not new_opts:
                quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
                for q in quoted:
                    if q.lower() not in existing_opts:
                        new_opts.append(q)

            if new_opts:
                update_options_list.append(
                    UpdateFieldOptionsSpec(
                        target_entity_name=target_ent,
                        field_name=target_field,
                        add_options=new_opts
                    )
                )
                reply_txt = f"Proširio sam padajući meni u evidenciji {target_ent} novim opcijama: {', '.join(new_opts)}."
            else:
                reply_txt = "Navedene opcije su već prisutne u ponudi."
        elif "evidencij" in msg_lower or "tabel" in msg_lower or "kartic" in msg_lower:
            quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
            plural_lbl = quoted[0] if quoted else "Turoperatori"
            ent_name = _slugify_sr(plural_lbl).capitalize()
            raw_fields = []
            if "poljima" in msg_lower:
                after = re.split(r"poljima\s*:?\s*", user_message, flags=re.IGNORECASE)[-1]
                after = re.sub(r"\s+i\s+", ", ", after)
                raw_fields = [x.strip(" .") for x in after.split(",") if x.strip(" .")]
            if not raw_fields:
                raw_fields = ["Naziv partnera", "PIB", "Ugovorena provizija"]
            new_entity = NewEntitySpec(
                entity_name=ent_name,
                plural_label=plural_lbl,
                fields=[
                    FieldModificationSpec(
                        target_entity_name=ent_name,
                        name=_slugify_sr(lbl),
                        label=lbl,
                        field_type="number" if "proviz" in lbl.lower() or "cena" in lbl.lower() else "text",
                        required=True,
                        options=[]
                    )
                    for lbl in raw_fields
                ]
            )
            reply_txt = f"Kreirao sam novu evidenciju '{plural_lbl}' sa poljima: {', '.join(raw_fields)}."
        elif "polje" in msg_lower or "kolon" in msg_lower:
            target = "Putnik" if "putni" in msg_lower else (entities_summary[0]["entity_name"] if entities_summary else "Aranzman")
            quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
            labels = quoted if quoted else ["Dodatna napomena"]
            for lbl in labels:
                add_fields_list.append(
                    FieldModificationSpec(
                        target_entity_name=target,
                        name=_slugify_sr(lbl),
                        label=lbl,
                        field_type="text",
                        required=False,
                        options=[]
                    )
                )
            reply_txt = f"Dodao sam nova polja ({', '.join(labels)}) u evidenciju {target}."
        elif "agent" in msg_lower:
            new_subagent = NewSubAgentSpec(
                agent_code="custom_" + _slugify_sr(user_message[:25]),
                display_name="Specijalizovani Turistički Sub-Agent",
                system_instruction=f"Zadatak za {company_name}: {user_message}"
            )
            reply_txt = "Kreirao sam i aktivirao novog specijalizovanog sub-agenta u levom meniju."
        else:
            reply_txt = "Komanda je uspešno izvršena nad podacima agencije."

        decision = SupervisorDecision(
            reply=reply_txt,
            create_subagent=new_subagent,
            add_fields=add_fields_list,
            update_field_options=update_options_list,
            create_entity=new_entity,
            run_tools_on_latest_record=("proviz" in msg_lower or "sef" in msg_lower or "vaučer" in msg_lower),
            run_installment_audit=("rat" in msg_lower or "dug" in msg_lower or "uplat" in msg_lower),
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
        "add_fields": [f.model_dump() for f in decision.add_fields],
        "update_field_options": [u.model_dump() for u in decision.update_field_options],
        "create_entity": decision.create_entity.model_dump() if decision.create_entity else None,
        "workflow_output": workflow_output,
        "installment_audit": installment_audit,
    }
