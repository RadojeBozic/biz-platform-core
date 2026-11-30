from typing import List, Literal, Optional
from pydantic import BaseModel, Field

class CustomFieldSchema(BaseModel):
    name: str = Field(description="Tehničko ime polja (snake_case), npr. broj_pasosa")
    label: str = Field(description="Ljudski čitljiv naziv polja na srpskom jeziku")
    field_type: Literal["text", "number", "date", "select", "currency"]
    required: bool = True
    options: Optional[List[str]] = Field(default_factory=list, description="Opcije ako je field_type='select'")

class CustomEntitySchema(BaseModel):
    entity_name: str = Field(description="Jednina naziva entiteta, npr. Aranzman ili Putnik")
    plural_label: str = Field(description="Množina za meni, npr. Aranžmani")
    fields: List[CustomFieldSchema]

class AgentConfigSchema(BaseModel):
    agent_code: str = Field(description="Jedinstveni snake_case kod agenta, npr. sef_billing_agent ili installment_tracker")
    display_name: str = Field(description="Naziv agenta u interfejsu")
    system_instruction: str = Field(description="Specifično uputstvo za agenta")

class TenantBlueprint(BaseModel):
    company_type: str = Field(description="Prepoznata delatnost firme na srpskom")
    industry_code: str = Field(description="Kod industrije, npr. travel_agency")
    active_modules: List[str] = Field(description="Lista aktivnih modula za ovu firmu")
    custom_entities: List[CustomEntitySchema] = Field(description="Prilagođene tabele/entiteti za firmu")
    enabled_agents: List[AgentConfigSchema] = Field(description="Konfigurisani AI sub-agenti")
