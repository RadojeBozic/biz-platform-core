from pydantic import BaseModel, Field
from typing import List, Literal

ModuleCode = Literal[
    "sef_e_invoices",        # SEF e-Fakture i knjižna odobrenja
    "contracts_registry",    # Registar ugovora (posredovanje / putovanja)
    "commission_calculator", # Obracun agencijske provizije
    "travel_vouchers",       # Turisticki vauceri i aranžmani
    "property_listings",     # Baza nekretnina i katastarskih podataka
    "crm_clients"            # Evidencija kupaca, zakupaca i putnika
]

class CustomFieldSchema(BaseModel):
    name: str = Field(description="Tehnicki naziv polja, npr. broj_parcele ili destinacija")
    label: str = Field(description="Naziv polja na srpskom jeziku za UI formu")
    field_type: Literal["text", "number", "date", "select", "currency"]
    required: bool = True
    options: List[str] = Field(default_factory=list, description="Opcije ako je tip select")

class CustomEntitySchema(BaseModel):
    entity_name: str = Field(description="Naziv entiteta, npr. Nekretnina ili Aranzman")
    plural_label: str = Field(description="Naziv u meniju, npr. Nekretnine ili Aranžmani")
    fields: List[CustomFieldSchema]

class AgentConfigSchema(BaseModel):
    agent_code: Literal["sef_billing_agent", "contract_assistant", "commission_auditor"]
    display_name: str
    system_instruction: str = Field(description="Specificno uputstvo za agenta prilagodeno ovoj firmi")

class TenantBlueprint(BaseModel):
    company_type: str = Field(description="Prepoznata delatnost na srpskom")
    industry_code: Literal["real_estate_agency", "travel_agency", "general_b2b"]
    active_modules: List[ModuleCode]
    custom_entities: List[CustomEntitySchema]
    enabled_agents: List[AgentConfigSchema]
