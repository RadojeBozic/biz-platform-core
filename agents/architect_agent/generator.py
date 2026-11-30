import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT_DIR))
load_dotenv(dotenv_path=ROOT_DIR / ".env", override=True)

from backend.app.schemas.blueprint import (
    TenantBlueprint,
    CustomEntitySchema,
    CustomFieldSchema,
    AgentConfigSchema,
)

FALLBACK_MODELS = [
    "gemma-4-31b-it",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]

SYSTEM_PROMPT = '''
Ti si vrhunski softverski arhitekta i poslovni konsultant za mala i srednja preduzeća u Srbiji.
Tvoj zadatak je da na osnovu opisa firme korisnika generišeš kompletan konfiguracioni plan (TenantBlueprint) za njenu poslovnu aplikaciju.

Pravila:
1. Prepoznaj delatnost (npr. real_estate_agency za agenciju za nekretnine, travel_agency za turističku agenciju).
2. Izaberi isključivo relevantne module iz dozvoljene liste (npr. obe delatnosti koriste sef_e_invoices, contracts_registry, commission_calculator, crm_clients, dok nekretnine koriste property_listings, a turizam travel_vouchers).
3. Definiši prilagođene entitete (custom_entities) i konkretna polja na srpskom jeziku (npr. za nekretnine: katastarska parcela, kvadratura, provizija u %; za turizam: broj vaučera, destinacija, datum polaska, cena aranžmana).
4. Konfiguriši AI agente (enabled_agents) sa preciznim uputstvima za tu delatnost (npr. obračun posredničke provizije od 2% ili 3%, priprema SEF e-fakture).
'''

def _dev_fallback_blueprint(activity_description: str) -> TenantBlueprint:
    desc = activity_description.lower()
    if "turist" in desc or "putov" in desc or "vaučer" in desc or "aranžman" in desc:
        return TenantBlueprint(
            company_type="Turistička agencija (subagent)",
            industry_code="travel_agency",
            active_modules=[
                "sef_e_invoices",
                "contracts_registry",
                "commission_calculator",
                "travel_vouchers",
                "crm_clients",
            ],
            custom_entities=[
                CustomEntitySchema(
                    entity_name="Aranzman",
                    plural_label="Aranžmani i vaučeri",
                    fields=[
                        CustomFieldSchema(name="broj_vaucera", label="Broj vaučera", field_type="text", required=True, options=[]),
                        CustomFieldSchema(name="destinacija", label="Destinacija", field_type="text", required=True, options=[]),
                        CustomFieldSchema(name="datum_polaska", label="Datum polaska", field_type="date", required=True, options=[]),
                        CustomFieldSchema(name="cena_aranzmana", label="Cena aranžmana", field_type="currency", required=True, options=[]),
                        CustomFieldSchema(name="subagentska_provizija", label="Subagentska provizija (%)", field_type="number", required=True, options=[]),
                    ],
                )
            ],
            enabled_agents=[
                AgentConfigSchema(
                    agent_code="sef_billing_agent",
                    display_name="SEF Agent za turističke fakture",
                    system_instruction="Pripremaj i šalji SEF e-fakture za subagentsku proviziju i aranžmane u skladu sa poreskim propisima RS.",
                ),
                AgentConfigSchema(
                    agent_code="contract_assistant",
                    display_name="Pomoćnik za ugovore o putovanju",
                    system_instruction="Generiši potvrde o putovanju, vaučere i prati rate uplata putnika.",
                ),
            ],
        )

    return TenantBlueprint(
        company_type="Agencija za nekretnine",
        industry_code="real_estate_agency",
        active_modules=[
            "sef_e_invoices",
            "contracts_registry",
            "commission_calculator",
            "property_listings",
            "crm_clients",
        ],
        custom_entities=[
            CustomEntitySchema(
                entity_name="Nekretnina",
                plural_label="Nekretnine",
                fields=[
                    CustomFieldSchema(name="naziv_nekretnine", label="Naziv oglasa", field_type="text", required=True, options=[]),
                    CustomFieldSchema(name="tip_nekretnine", label="Tip nekretnine", field_type="select", required=True, options=["Stan", "Lokal", "Kuća", "Zemljište"]),
                    CustomFieldSchema(name="kvadratura", label="Kvadratura (m2)", field_type="number", required=True, options=[]),
                    CustomFieldSchema(name="katastarska_parcela", label="Katastarska parcela", field_type="text", required=False, options=[]),
                    CustomFieldSchema(name="cena", label="Cena", field_type="currency", required=True, options=[]),
                ],
            )
        ],
        enabled_agents=[
            AgentConfigSchema(
                agent_code="sef_billing_agent",
                display_name="SEF Agent za fakturisanje",
                system_instruction="Generiši i šalji SEF e-fakture za usluge posredovanja u prometu nepokretnosti.",
            ),
            AgentConfigSchema(
                agent_code="commission_auditor",
                display_name="Kontrolor posredničke provizije",
                system_instruction="Obračunaj posredničku proviziju (2%) na ugovorenu cenu nekretnine.",
            ),
        ],
    )

def generate_tenant_blueprint(activity_description: str) -> TenantBlueprint:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY nije pronađen u .env fajlu!")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=10_000),
    )

    for model_name in FALLBACK_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=f"Opiši konfiguraciju sistema za sledeću firmu: {activity_description}",
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=TenantBlueprint,
                    temperature=0.2,
                ),
            )
            print(f"[OK] Plan uspešno generisan pomoću modela: {model_name}")
            return TenantBlueprint.model_validate_json(response.text)
        except Exception as e:
            print(f"[Fallback] Model {model_name} nije odgovorio na vreme ({type(e).__name__}), prebacujem...")
            time.sleep(0.5)

    print("[Dev Fallback] Koristim lokalni Dev Blueprint.")
    return _dev_fallback_blueprint(activity_description)

if __name__ == "__main__":
    print("--- TEST 1: AGENCIJA ZA NEKRETNINE ---")
    re_plan = generate_tenant_blueprint(
        "Otvaram agenciju za promet i zakup nepokretnosti u Beogradu. Radimo posredovanje pri prodaji stanova i lokala, naplaćujemo posredničku proviziju 2% i izdajemo e-fakture."
    )
    print(re_plan.model_dump_json(indent=2))

    print("\n--- TEST 2: TURISTIČKA AGENCIJA ---")
    travel_plan = generate_tenant_blueprint(
        "Pokrećem turističku agenciju subagenta. Prodajemo letovanja i zimovanja, izdajemo putničke vaučere, pratimo rate putnika i obračunavamo subagentsku proviziju."
    )
    print(travel_plan.model_dump_json(indent=2))
