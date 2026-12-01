import os
import re
import uuid
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Any, Dict, List
from uuid import UUID
from fastapi import FastAPI, Depends, HTTPException, status, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.database import engine, Base, get_db
from backend.app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_tenant,
)
from backend.app.models.tenant import Tenant, User, DynamicRecord
from backend.app.schemas.blueprint import TenantBlueprint, CustomEntitySchema, CustomFieldSchema
from agents.architect_agent.generator import generate_tenant_blueprint
from agents.travel_suite.supervisor import run_record_workflow, ask_supervisor
from agents.travel_suite.web_designer import default_website_blueprint, design_agency_website
from agents.travel_suite.tools import (
    audit_passenger_installments,
    generate_voucher_pdf_bytes,
    generate_sef_ubl_xml,
)

UPLOAD_ROOT = Path("uploads")
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)

PASSENGER_ENTITY_SCHEMA = CustomEntitySchema(
    entity_name="Putnik",
    plural_label="Putnici i rate",
    fields=[
        CustomFieldSchema(name="ime_prezime", label="Ime i prezime putnika", field_type="text", required=True, options=[]),
        CustomFieldSchema(name="broj_pasosa", label="Broj pasoša", field_type="text", required=True, options=[]),
        CustomFieldSchema(name="telefon", label="Telefon / Kontakt", field_type="text", required=True, options=[]),
        CustomFieldSchema(name="aranzman", label="Aranžman / Destinacija", field_type="text", required=True, options=[]),
        CustomFieldSchema(name="datum_polaska", label="Datum polaska", field_type="date", required=True, options=[]),
        CustomFieldSchema(name="ukupna_cena", label="Ukupna cena (EUR)", field_type="currency", required=True, options=[]),
        CustomFieldSchema(name="uplaceni_avans", label="Uplaćeni avans (EUR)", field_type="currency", required=True, options=[]),
        CustomFieldSchema(name="rok_uplate", label="Rok za ostatak duga", field_type="date", required=True, options=[]),
    ]
)

def _make_slug(name: str, suffix: str = "") -> str:
    repl = {"č": "c", "ć": "c", "š": "s", "ž": "z", "đ": "dj"}
    s = name.lower().strip()
    for k, v in repl.items():
        s = s.replace(k, v)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    base = s or "agencija"
    return f"{base}-{suffix}" if suffix else base

def _ensure_travel_entities(bp: TenantBlueprint) -> TenantBlueprint:
    if bp.industry_code == "travel_agency":
        names = [e.entity_name for e in bp.custom_entities]
        if "Putnik" not in names:
            bp.custom_entities.append(PASSENGER_ENTITY_SCHEMA)
    return bp

async def _sync_tenant_defaults(tenant: Tenant, db: AsyncSession) -> TenantBlueprint:
    bp = _ensure_travel_entities(TenantBlueprint.model_validate(tenant.blueprint_json))
    dirty = False
    if bp.model_dump() != tenant.blueprint_json:
        tenant.blueprint_json = bp.model_dump()
        flag_modified(tenant, "blueprint_json")
        dirty = True
    if not tenant.slug:
        tenant.slug = _make_slug(tenant.company_name, str(tenant.id)[:4])
        dirty = True
    if not tenant.website_json:
        tenant.website_json = default_website_blueprint(tenant.company_name, tenant.activity_description)
        flag_modified(tenant, "website_json")
        dirty = True
    if dirty:
        await db.commit()
        await db.refresh(tenant)
    return bp

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("ALTER TABLE tenants ADD COLUMN IF NOT EXISTS slug VARCHAR(255) UNIQUE;"))
        await conn.execute(text("ALTER TABLE tenants ADD COLUMN IF NOT EXISTS website_json JSONB;"))
    yield

app = FastAPI(
    title="Biz Platform Core API",
    description="Multi-tenant B2B SaaS Meta-Generator sa Upload-om, Web Sajt Studiom i brisanjem",
    version="0.8.0",
    lifespan=lifespan
)

app.mount("/uploads", StaticFiles(directory=str(UPLOAD_ROOT)), name="uploads")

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
    email: EmailStr
    password: str
    activity_description: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class AuthTenantResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: UUID
    slug: str
    company_name: str
    role: str = "owner"
    blueprint: TenantBlueprint

class TenantWorkspaceResponse(BaseModel):
    tenant_id: UUID
    slug: str
    company_name: str
    pib: str | None
    blueprint: TenantBlueprint
    website_json: Dict[str, Any]

class DynamicRecordCreate(BaseModel):
    data: Dict[str, Any]

class DynamicRecordResponse(BaseModel):
    id: UUID
    entity_name: str
    data: Dict[str, Any]

class ExecuteWorkflowRequest(BaseModel):
    record_id: UUID
    commission_rate: float = 12.0

class SupervisorChatRequest(BaseModel):
    message: str

class PublicBookingRequest(BaseModel):
    ime_prezime: str
    broj_pasosa: str
    telefon: str
    aranzman: str
    datum_polaska: str
    ukupna_cena: float
    uplaceni_avans: float = 0.0
    rok_uplate: str

@app.post("/api/v1/auth/register-tenant", response_model=AuthTenantResponse)
async def register_tenant(
    payload: OnboardingRequest,
    db: AsyncSession = Depends(get_db)
):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Korisnik sa ovim email-om već postoji.")

    blueprint = _ensure_travel_entities(generate_tenant_blueprint(payload.activity_description))
    base_slug = _make_slug(payload.company_name)
    slug_exists = await db.execute(select(Tenant).where(Tenant.slug == base_slug))
    final_slug = _make_slug(payload.company_name, "rs") if slug_exists.scalar_one_or_none() else base_slug

    new_tenant = Tenant(
        company_name=payload.company_name,
        slug=final_slug,
        pib=payload.pib,
        activity_description=payload.activity_description,
        industry_code=blueprint.industry_code,
        blueprint_json=blueprint.model_dump(),
        website_json=default_website_blueprint(payload.company_name, payload.activity_description)
    )
    db.add(new_tenant)
    await db.flush()

    new_user = User(
        tenant_id=new_tenant.id,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="owner"
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_tenant)
    await db.refresh(new_user)

    token = create_access_token(user_id=new_user.id, tenant_id=new_tenant.id)
    return AuthTenantResponse(
        access_token=token,
        tenant_id=new_tenant.id,
        slug=new_tenant.slug,
        company_name=new_tenant.company_name,
        blueprint=blueprint
    )

@app.post("/api/v1/auth/login", response_model=AuthTenantResponse)
async def login_tenant(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Pogrešan email ili lozinka.")

    tenant_res = await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))
    tenant = tenant_res.scalar_one()
    bp = await _sync_tenant_defaults(tenant, db)

    token = create_access_token(user_id=user.id, tenant_id=tenant.id)
    return AuthTenantResponse(
        access_token=token,
        tenant_id=tenant.id,
        slug=tenant.slug,
        company_name=tenant.company_name,
        role=user.role,
        blueprint=bp
    )

@app.get("/api/v1/workspace/me", response_model=TenantWorkspaceResponse)
async def get_my_workspace(
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    bp = await _sync_tenant_defaults(current_tenant, db)
    return TenantWorkspaceResponse(
        tenant_id=current_tenant.id,
        slug=current_tenant.slug,
        company_name=current_tenant.company_name,
        pib=current_tenant.pib,
        blueprint=bp,
        website_json=current_tenant.website_json
    )

# --- UPLOAD FOTOGRAFIJA I DOKUMENATA (IZOLOVANO PO TENANT-U) ---

@app.post("/api/v1/upload")
async def upload_tenant_file(
    file: UploadFile = File(...),
    current_tenant: Tenant = Depends(get_current_tenant)
):
    allowed_ext = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".doc", ".docx"}
    orig_name = file.filename or "fajl"
    ext = Path(orig_name).suffix.lower()
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail="Dozvoljeni su samo JPG, PNG, WEBP, PDF i DOCX fajlovi.")

    tenant_dir = UPLOAD_ROOT / str(current_tenant.id)
    tenant_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex[:12]}{ext}"
    dest_path = tenant_dir / safe_filename

    content = await file.read()
    dest_path.write_bytes(content)

    public_url = f"http://127.0.0.1:8000/uploads/{current_tenant.id}/{safe_filename}"
    return {
        "url": public_url,
        "filename": orig_name,
        "is_image": ext in {".jpg", ".jpeg", ".png", ".webp"}
    }

# --- CRUD + BRISANJE ZAPISA ---

@app.post("/api/v1/records/{entity_name}", response_model=DynamicRecordResponse)
async def create_dynamic_record(
    entity_name: str,
    payload: DynamicRecordCreate,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    record = DynamicRecord(
        tenant_id=current_tenant.id,
        entity_name=entity_name,
        data=payload.data
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return DynamicRecordResponse(
        id=record.id,
        entity_name=record.entity_name,
        data=record.data
    )

@app.get("/api/v1/records/{entity_name}", response_model=List[DynamicRecordResponse])
async def list_dynamic_records(
    entity_name: str,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord)
        .where(DynamicRecord.tenant_id == current_tenant.id, DynamicRecord.entity_name == entity_name)
        .order_by(DynamicRecord.created_at.desc())
    )
    records = result.scalars().all()
    return [
        DynamicRecordResponse(
            id=r.id,
            entity_name=r.entity_name,
            data=r.data
        )
        for r in records
    ]

@app.put("/api/v1/records/item/{record_id}", response_model=DynamicRecordResponse)
async def update_dynamic_record(
    record_id: UUID,
    payload: DynamicRecordCreate,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord).where(
            DynamicRecord.id == record_id,
            DynamicRecord.tenant_id == current_tenant.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Zapis nije pronađen.")

    record.data = payload.data
    flag_modified(record, "data")
    await db.commit()
    await db.refresh(record)
    return DynamicRecordResponse(
        id=record.id,
        entity_name=record.entity_name,
        data=record.data
    )

@app.delete("/api/v1/records/item/{record_id}")
async def delete_dynamic_record(
    record_id: UUID,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord).where(
            DynamicRecord.id == record_id,
            DynamicRecord.tenant_id == current_tenant.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Zapis nije pronađen.")
    await db.delete(record)
    await db.commit()
    return {"deleted": True, "id": str(record_id)}

@app.delete("/api/v1/agents/{agent_code}")
async def delete_subagent(
    agent_code: str,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    bp = dict(current_tenant.blueprint_json)
    agents_list = [a for a in bp.get("enabled_agents", []) if a.get("agent_code") != agent_code]
    bp["enabled_agents"] = agents_list
    current_tenant.blueprint_json = bp
    flag_modified(current_tenant, "blueprint_json")
    await db.commit()
    await db.refresh(current_tenant)
    return {"updated_blueprint": current_tenant.blueprint_json}

@app.post("/api/v1/agents/execute-record")
async def execute_agents_on_record(
    payload: ExecuteWorkflowRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord).where(
            DynamicRecord.id == payload.record_id,
            DynamicRecord.tenant_id == current_tenant.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Zapis nije pronađen.")

    return {
        "record_id": str(record.id),
        **run_record_workflow(
            company_name=current_tenant.company_name,
            pib=current_tenant.pib,
            record_data=record.data,
            commission_rate=payload.commission_rate
        )
    }

@app.get("/api/v1/export/voucher-pdf/{record_id}")
async def download_voucher_pdf(
    record_id: UUID,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord).where(
            DynamicRecord.id == record_id,
            DynamicRecord.tenant_id == current_tenant.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Zapis nije pronađen.")

    pdf_bytes = generate_voucher_pdf_bytes(
        company_name=current_tenant.company_name,
        pib=current_tenant.pib,
        record_data=record.data
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="vaucer-{str(record_id)[:8]}.pdf"'}
    )

@app.get("/api/v1/export/sef-xml/{record_id}")
async def download_sef_xml(
    record_id: UUID,
    commission_rate: float = 12.0,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(DynamicRecord).where(
            DynamicRecord.id == record_id,
            DynamicRecord.tenant_id == current_tenant.id
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Zapis nije pronađen.")

    xml_str = generate_sef_ubl_xml(
        company_name=current_tenant.company_name,
        pib=current_tenant.pib,
        record_data=record.data,
        commission_rate=commission_rate
    )
    return Response(
        content=xml_str.encode("utf-8"),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="sef-faktura-{str(record_id)[:8]}.xml"'}
    )

@app.get("/api/v1/agents/audit-installments")
async def run_installment_audit_endpoint(
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(DynamicRecord)
        .where(DynamicRecord.tenant_id == current_tenant.id, DynamicRecord.entity_name == "Putnik")
        .order_by(DynamicRecord.created_at.desc())
    )
    passengers = [r.data for r in res.scalars().all()]
    return audit_passenger_installments(passengers)

@app.post("/api/v1/agents/web-designer")
async def chat_with_web_designer(
    payload: SupervisorChatRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    await _sync_tenant_defaults(current_tenant, db)
    result = design_agency_website(
        company_name=current_tenant.company_name,
        activity_description=current_tenant.activity_description,
        current_website=current_tenant.website_json,
        user_message=payload.message
    )
    current_tenant.website_json = result["website"]
    flag_modified(current_tenant, "website_json")
    await db.commit()
    await db.refresh(current_tenant)

    return {
        "reply": result["reply"],
        "suggested_quick_replies": result["suggested_quick_replies"],
        "website_json": current_tenant.website_json,
        "slug": current_tenant.slug
    }

@app.post("/api/v1/agents/supervisor")
async def chat_with_supervisor(
    payload: SupervisorChatRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    rec_res = await db.execute(
        select(DynamicRecord)
        .where(DynamicRecord.tenant_id == current_tenant.id, DynamicRecord.entity_name != "Putnik")
        .order_by(DynamicRecord.created_at.desc())
    )
    records_data = [r.data for r in rec_res.scalars().all()]

    pax_res = await db.execute(
        select(DynamicRecord)
        .where(DynamicRecord.tenant_id == current_tenant.id, DynamicRecord.entity_name == "Putnik")
        .order_by(DynamicRecord.created_at.desc())
    )
    pax_data = [r.data for r in pax_res.scalars().all()]

    ai_result = ask_supervisor(
        company_name=current_tenant.company_name,
        pib=current_tenant.pib,
        blueprint_dict=current_tenant.blueprint_json,
        records=records_data,
        passenger_records=pax_data,
        user_message=payload.message
    )

    bp = dict(current_tenant.blueprint_json)
    changed = False

    if ai_result.get("new_subagent"):
        agents_list = list(bp.get("enabled_agents", []))
        agents_list.append(ai_result["new_subagent"])
        bp["enabled_agents"] = agents_list
        changed = True

    if ai_result.get("add_fields"):
        entities_list = list(bp.get("custom_entities", []))
        for new_f in ai_result["add_fields"]:
            target_name = new_f.get("target_entity_name", "")
            field_obj = {
                "name": new_f["name"],
                "label": new_f["label"],
                "field_type": new_f.get("field_type", "text"),
                "required": new_f.get("required", False),
                "options": new_f.get("options", [])
            }
            matched = False
            for ent in entities_list:
                if ent["entity_name"].lower() == target_name.lower():
                    existing_names = [f["name"] for f in ent["fields"]]
                    if field_obj["name"] not in existing_names:
                        ent["fields"].append(field_obj)
                        changed = True
                    matched = True
                    break
            if not matched and entities_list:
                existing_names = [f["name"] for f in entities_list[0]["fields"]]
                if field_obj["name"] not in existing_names:
                    entities_list[0]["fields"].append(field_obj)
                    changed = True
        bp["custom_entities"] = entities_list

    if ai_result.get("remove_fields"):
        entities_list = list(bp.get("custom_entities", []))
        for rem in ai_result["remove_fields"]:
            t_ent = rem.get("target_entity_name", "").lower()
            needle = rem.get("field_name_or_label", "").lower().strip()
            for ent in entities_list:
                if not t_ent or ent["entity_name"].lower() == t_ent:
                    before_len = len(ent["fields"])
                    ent["fields"] = [
                        f for f in ent["fields"]
                        if f["name"].lower() != needle and f["label"].lower() != needle
                    ]
                    if len(ent["fields"]) < before_len:
                        changed = True
        bp["custom_entities"] = entities_list

    if ai_result.get("delete_entity_name"):
        del_name = ai_result["delete_entity_name"].lower()
        entities_list = list(bp.get("custom_entities", []))
        filtered = [e for e in entities_list if e["entity_name"].lower() != del_name]
        if len(filtered) < len(entities_list):
            bp["custom_entities"] = filtered
            changed = True

    if ai_result.get("update_field_options"):
        entities_list = list(bp.get("custom_entities", []))
        for upd in ai_result["update_field_options"]:
            t_ent = upd.get("target_entity_name", "").lower()
            f_name = upd.get("field_name", "").lower()
            new_opts = upd.get("add_options", [])
            for ent in entities_list:
                if not t_ent or ent["entity_name"].lower() == t_ent:
                    for fld in ent["fields"]:
                        if fld["name"].lower() == f_name or (not f_name and fld.get("field_type") == "select"):
                            opts = list(fld.get("options") or [])
                            for opt in new_opts:
                                if opt not in opts:
                                    opts.append(opt)
                                    changed = True
                            fld["options"] = opts
        bp["custom_entities"] = entities_list

    if ai_result.get("create_entity"):
        ce = ai_result["create_entity"]
        entities_list = list(bp.get("custom_entities", []))
        existing_ent_names = [e["entity_name"].lower() for e in entities_list]
        if ce["entity_name"].lower() not in existing_ent_names:
            entities_list.append({
                "entity_name": ce["entity_name"],
                "plural_label": ce["plural_label"],
                "fields": [
                    {
                        "name": f["name"],
                        "label": f["label"],
                        "field_type": f.get("field_type", "text"),
                        "required": f.get("required", False),
                        "options": f.get("options", [])
                    }
                    for f in ce.get("fields", [])
                ]
            })
            bp["custom_entities"] = entities_list
            changed = True

    if changed:
        current_tenant.blueprint_json = bp
        flag_modified(current_tenant, "blueprint_json")
        await db.commit()
        await db.refresh(current_tenant)

    return {
        **ai_result,
        "updated_blueprint": current_tenant.blueprint_json
    }

@app.get("/api/v1/public/{slug}/site")
async def get_public_agency_site(slug: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Tenant).where(Tenant.slug == slug))
    tenant = res.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Turistička agencija nije pronađena.")

    bp = await _sync_tenant_defaults(tenant, db)
    primary_entity = bp.custom_entities[0] if bp.custom_entities else None
    season_options: List[str] = []
    if primary_entity:
        for fld in primary_entity.fields:
            if fld.field_type == "select" and fld.options:
                season_options = fld.options
                break

    rec_res = await db.execute(
        select(DynamicRecord)
        .where(
            DynamicRecord.tenant_id == tenant.id,
            DynamicRecord.entity_name == (primary_entity.entity_name if primary_entity else "Aranzman")
        )
        .order_by(DynamicRecord.created_at.desc())
    )

    HIDDEN_PUBLIC_KEYS = {"ime_turoperatora", "broj_ugovora", "ugovorena_provizija"}
    offers = []
    for r in rec_res.scalars().all():
        clean_data = {k: v for k, v in r.data.items() if k not in HIDDEN_PUBLIC_KEYS}
        offers.append({"id": str(r.id), "data": clean_data})

    return {
        "company_name": tenant.company_name,
        "pib": tenant.pib,
        "slug": tenant.slug,
        "website": tenant.website_json,
        "season_options": season_options,
        "offers": offers
    }

@app.post("/api/v1/public/{slug}/book")
async def submit_public_booking(
    slug: str,
    payload: PublicBookingRequest,
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(select(Tenant).where(Tenant.slug == slug))
    tenant = res.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Turistička agencija nije pronađena.")

    passenger_record = DynamicRecord(
        tenant_id=tenant.id,
        entity_name="Putnik",
        data={
            "ime_prezime": f"{payload.ime_prezime} [ONLINE SAJT]",
            "broj_pasosa": payload.broj_pasosa,
            "telefon": payload.telefon,
            "aranzman": payload.aranzman,
            "datum_polaska": payload.datum_polaska,
            "ukupna_cena": payload.ukupna_cena,
            "uplaceni_avans": payload.uplaceni_avans,
            "rok_uplate": payload.rok_uplate,
        }
    )
    db.add(passenger_record)
    await db.commit()
    return {"status": "ok", "message": "Vaša rezervacija je uspešno evidentirana u sistemu agencije."}



# --- PLATFORM ADMIN ENDPOINTI (EVIDENCIJA REGISTROVANIH KORISNIKA I FIRMI) ---

@app.get("/api/v1/admin/overview")
async def get_admin_overview(
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db)
):
    user_res = await db.execute(select(User).where(User.tenant_id == current_tenant.id))
    current_user = user_res.scalars().first()
    admin_email_env = os.getenv("PLATFORM_ADMIN_EMAIL", "").strip().lower()

    is_platform_admin = bool(
        current_user and (
            current_user.role == "superadmin"
            or (admin_email_env and current_user.email.lower() == admin_email_env)
        )
    )
    if not is_platform_admin:
        raise HTTPException(status_code=403, detail="Pristup dozvoljen samo administratoru Express-Web platforme.")

    tenants_res = await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))
    all_tenants = tenants_res.scalars().all()

    items = []
    for t in all_tenants:
        u_res = await db.execute(select(User).where(User.tenant_id == t.id))
        owner = u_res.scalars().first()
        rec_res = await db.execute(select(DynamicRecord).where(DynamicRecord.tenant_id == t.id))
        rec_count = len(rec_res.scalars().all())
        items.append({
            "tenant_id": str(t.id),
            "company_name": t.company_name,
            "slug": t.slug,
            "pib": t.pib or "-",
            "industry_code": t.industry_code,
            "owner_email": owner.email if owner else "-",
            "role": owner.role if owner else "owner",
            "records_count": rec_count,
            "created_at": t.created_at.strftime("%d.%m.%Y. %H:%M") if t.created_at else "-"
        })

    return {
        "total_tenants": len(items),
        "tenants": items
    }


