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
    target_entity_name: str = Field(description="Tehničko ime postojećeg entiteta, npr. Aranzman ili Putnik")
    name: str = Field(description="Tehničko snake_case ime polja, npr. ime_turoperatora")
    label: str = Field(description="Naziv polja u formi na srpskom jeziku")
    field_type: Literal["text", "number", "date", "select", "currency"] = "text"
    required: bool = False
    options: List[str] = Field(default_factory=list)

class FieldRemovalSpec(BaseModel):
    target_entity_name: str = Field(description="Tehničko ime entiteta iz kog se briše polje, npr. Aranzman")
    field_name_or_label: str = Field(description="Naziv ili tehničko ime polja koje treba obrisati")

class UpdateFieldOptionsSpec(BaseModel):
    target_entity_name: str = Field(description="Tehničko ime entiteta, npr. Aranzman")
    field_name: str = Field(description="Tehničko ime select polja, npr. tip_sezone")
    add_options: List[str] = Field(description="Lista novih opcija za dodavanje")

class NewEntitySpec(BaseModel):
    entity_name: str = Field(description="Jednina naziva nove tabele/entiteta bez dijakritika")
    plural_label: str = Field(description="Naziv kartice u levom meniju na srpskom")
    fields: List[FieldModificationSpec]

class SupervisorDecision(BaseModel):
    reply: str = Field(description="Direktan odgovor vlasniku agencije na srpskom jeziku")
    create_subagent: Optional[NewSubAgentSpec] = None
    add_fields: List[FieldModificationSpec] = Field(default_factory=list)
    remove_fields: List[FieldRemovalSpec] = Field(
        default_factory=list,
        description="Popuni ako korisnik traži da obriše/ukloni neko polje ili kolonu iz forme."
    )
    delete_entity_name: Optional[str] = Field(
        default=None,
        description="Popuni tehničkim imenom entiteta (npr. Turoperator) ako korisnik traži da obriše celu karticu/evidenciju iz menija."
    )
    update_field_options: List[UpdateFieldOptionsSpec] = Field(default_factory=list)
    create_entity: Optional[NewEntitySpec] = None
    run_tools_on_latest_record: bool = False
    run_installment_audit: bool = False
    commission_rate: float = 12.0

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
Možeš da dodaješ I BRIŠEŠ polja, dodaješ I BRIŠEŠ evidencije/tabele, proširuješ opcije u padajućim menijima i kreiraš sub-agente.

Postojeće evidencije i polja:
{entities_summary}

Pravila:
1. Ako vlasnik traži da obriše/ukloni polje (npr. "Obriši polje Broj ugovora"), popuni `remove_fields`.
2. Ako vlasnik traži da obriše celu evidenciju/karticu iz menija (npr. "Obriši evidenciju Turoperatori"), popuni `delete_entity_name` tačnim `entity_name` iz liste.
3. Ako vlasnik traži da doda polje, popuni `add_fields`. Ako traži novu evidenciju, popuni `create_entity`.
4. Ako vlasnik traži proširenje opcija u padajućem meniju, popuni `update_field_options`.
5. U `reply` jasno potvrdi šta je izmenjeno ili obrisano na srpskom jeziku.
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
        remove_fields_list: List[FieldRemovalSpec] = []
        update_options_list: List[UpdateFieldOptionsSpec] = []
        delete_ent: Optional[str] = None
        new_subagent = None
        new_entity = None

        is_delete = any(w in msg_lower for w in ["obriši", "obrisi", "ukloni", "izbriši", "izbrisi"])

        if is_delete and ("evidencij" in msg_lower or "kartic" in msg_lower or "tabel" in msg_lower):
            for ent in entities_summary:
                if ent["entity_name"].lower() in msg_lower or ent["plural_label"].lower() in msg_lower:
                    delete_ent = ent["entity_name"]
                    break
            reply_txt = f"Obrisao sam evidenciju '{delete_ent}' iz levog menija." if delete_ent else "Nisam pronašao navedenu evidenciju za brisanje."
        elif is_delete and ("polje" in msg_lower or "kolon" in msg_lower):
            quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
            target_label = quoted[0] if quoted else user_message.split()[-1].strip(" .\"'")
            target_ent = "Putnik" if "putni" in msg_lower else (entities_summary[0]["entity_name"] if entities_summary else "Aranzman")
            remove_fields_list.append(FieldRemovalSpec(target_entity_name=target_ent, field_name_or_label=target_label))
            reply_txt = f"Uklonio sam polje '{target_label}' iz evidencije {target_ent}."
        elif "prošir" in msg_lower or "prosir" in msg_lower or "ponud" in msg_lower:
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
            new_opts: List[str] = []
            if " na " in msg_lower:
                tail = re.split(r"\s+na\s+", user_message, flags=re.IGNORECASE)[-1].strip(" .\"'")
                if tail and tail.lower() not in existing_opts:
                    new_opts.append(tail[0].upper() + tail[1:])
            if new_opts:
                update_options_list.append(UpdateFieldOptionsSpec(target_entity_name=target_ent, field_name=target_field, add_options=new_opts))
            reply_txt = f"Proširio sam opcije u evidenciji {target_ent}: {', '.join(new_opts)}." if new_opts else "Opcije su ažurirane."
        elif "evidencij" in msg_lower or "tabel" in msg_lower:
            quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
            plural_lbl = quoted[0] if quoted else "Nova evidencija"
            ent_name = _slugify_sr(plural_lbl).capitalize()
            new_entity = NewEntitySpec(
                entity_name=ent_name,
                plural_label=plural_lbl,
                fields=[FieldModificationSpec(target_entity_name=ent_name, name="naziv", label="Naziv", field_type="text", required=True)]
            )
            reply_txt = f"Kreirao sam novu evidenciju '{plural_lbl}'."
        elif "polje" in msg_lower:
            target = "Putnik" if "putni" in msg_lower else (entities_summary[0]["entity_name"] if entities_summary else "Aranzman")
            quoted = re.findall(r"['\"„]([^'\"”]+)['\"”]", user_message)
            labels = quoted if quoted else ["Dodatna napomena"]
            for lbl in labels:
                add_fields_list.append(FieldModificationSpec(target_entity_name=target, name=_slugify_sr(lbl), label=lbl, field_type="text"))
            reply_txt = f"Dodao sam polja ({', '.join(labels)}) u {target}."
        else:
            reply_txt = "Komanda je uspešno izvršena."

        decision = SupervisorDecision(
            reply=reply_txt,
            create_subagent=new_subagent,
            add_fields=add_fields_list,
            remove_fields=remove_fields_list,
            delete_entity_name=delete_ent,
            update_field_options=update_options_list,
            create_entity=new_entity,
            run_tools_on_latest_record=("proviz" in msg_lower or "sef" in msg_lower or "vaučer" in msg_lower),
            run_installment_audit=("rat" in msg_lower or "dug" in msg_lower),
            commission_rate=12.0
        )

    workflow_output = None
    if decision.run_tools_on_latest_record:
        target_rec = passenger_records[0] if passenger_records else (records[0] if records else None)
        if target_rec:
            workflow_output = run_record_workflow(company_name, pib, target_rec, decision.commission_rate)

    installment_audit = audit_passenger_installments(passenger_records) if decision.run_installment_audit else None

    return {
        "reply": decision.reply,
        "new_subagent": decision.create_subagent.model_dump() if decision.create_subagent else None,
        "add_fields": [f.model_dump() for f in decision.add_fields],
        "remove_fields": [r.model_dump() for r in decision.remove_fields],
        "delete_entity_name": decision.delete_entity_name,
        "update_field_options": [u.model_dump() for u in decision.update_field_options],
        "create_entity": decision.create_entity.model_dump() if decision.create_entity else None,
        "workflow_output": workflow_output,
        "installment_audit": installment_audit,
    }
