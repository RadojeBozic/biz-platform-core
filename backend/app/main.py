from contextlib import asynccontextmanager
from typing import Any, Dict, List
from uuid import UUID
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import engine, Base, get_db
from backend.app.models.tenant import Tenant, DynamicRecord
from backend.app.schemas.blueprint import TenantBlueprint
from agents.architect_agent.generator import generate_tenant_blueprint

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(
    title="Biz Platform Core API",
    description="Multi-tenant B2B SaaS Meta-Generator sa AI agentima",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class OnboardingRequest(BaseModel):
    company_name: str
    pib: str | None = None
    activity_description: str

class OnboardingResponse(BaseModel):
    tenant_id: UUID
    company_name: str
    blueprint: TenantBlueprint

class DynamicRecordCreate(BaseModel):
    data: Dict[str, Any]

class DynamicRecordResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    entity_name: str
    data: Dict[str, Any]

@app.post("/api/v1/onboarding/generate", response_model=OnboardingResponse)
async def create_tenant_from_description(
    payload: OnboardingRequest,
    db: AsyncSession = Depends(get_db)
):
    blueprint = generate_tenant_blueprint(payload.activity_description)
    
    new_tenant = Tenant(
        company_name=payload.company_name,
        pib=payload.pib,
        activity_description=payload.activity_description,
        industry_code=blueprint.industry_code,
        blueprint_json=blueprint.model_dump()
    )
    db.add(new_tenant)
    await db.commit()
    await db.refresh(new_tenant)
    
    return OnboardingResponse(
        tenant_id=new_tenant.id,
        company_name=new_tenant.company_name,
        blueprint=blueprint
    )

@app.get("/api/v1/tenants", response_model=List[OnboardingResponse])
async def list_tenants(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    tenants = result.scalars().all()
    return [
        OnboardingResponse(
            tenant_id=t.id,
            company_name=t.company_name,
            blueprint=TenantBlueprint.model_validate(t.blueprint_json)
        )
        for t in tenants
    ]

@app.post("/api/v1/records/{entity_name}", response_model=DynamicRecordResponse)
async def create_dynamic_record(
    entity_name: str,
    payload: DynamicRecordCreate,
    x_tenant_id: UUID = Header(..., description="ID firme (Tenant-a)"),
    db: AsyncSession = Depends(get_db)
):
    record = DynamicRecord(
        tenant_id=x_tenant_id,
        entity_name=entity_name,
        data=payload.data
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return DynamicRecordResponse(
        id=record.id,
        tenant_id=record.tenant_id,
        entity_name=record.entity_name,
        data=record.data
    )

@app.get("/api/v1/records/{entity_name}", response_model=List[DynamicRecordResponse])
async def list_dynamic_records(
    entity_name: str,
    x_tenant_id: UUID = Header(..., description="ID firme (Tenant-a)"),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord)
        .where(DynamicRecord.tenant_id == x_tenant_id, DynamicRecord.entity_name == entity_name)
        .order_by(DynamicRecord.created_at.desc())
    )
    records = result.scalars().all()
    return [
        DynamicRecordResponse(
            id=r.id,
            tenant_id=r.tenant_id,
            entity_name=r.entity_name,
            data=r.data
        )
        for r in records
    ]
