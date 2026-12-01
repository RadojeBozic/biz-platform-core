import os
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=ROOT_DIR / ".env", override=True)

DESIGNER_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemma-4-31b-it",
]

class FaqItem(BaseModel):
    question: str
    answer: str

class WebsiteBlueprint(BaseModel):
    hero_title: str = Field(description="Glavni naslov na vrhu sajta agencije")
    hero_subtitle: str = Field(description="Podnaslov ispod glavnog naslova")
    theme_color: Literal["ocean", "emerald", "amber", "indigo"] = Field(
        default="ocean",
        description="Šema boja sajta: ocean (morsko plava), emerald (smaragdna), amber (zlatno-topla), indigo (moderna tamno plava)"
    )
    navbar_links: List[str] = Field(
        default_factory=lambda: ["O nama", "Naša ponuda", "First i Last minute", "Kontakt"],
        description="Stavke u gornjoj navigaciji sajta"
    )
    show_search_bar: bool = True
    show_first_last_minute: bool = True
    about_title: str = "O našoj agenciji"
    about_text: str = Field(description="Kratak, profesionalan opis agencije za posetioce")
    show_faq: bool = False
    faq_items: List[FaqItem] = Field(default_factory=list)
    show_footer: bool = True
    contact_phone: str = "+381 11 000 000"
    contact_email: str = "info@agencija.rs"
    contact_address: str = "Beograd, Srbija"

class WebDesignerTurnOutput(BaseModel):
    reply: str = Field(description="Odgovor dizajnera sajta vlasniku agencije, uključujući konkretna pitanja za dalje poboljšanje sajta")
    suggested_quick_replies: List[str] = Field(
        default_factory=list,
        description="3 do 4 kratka predloga odgovora za brze dugmiće, npr. 'Dodaj FAQ sekciju', 'Dodaj donju navigaciju', 'Boja: Morsko plava'"
    )
    website: WebsiteBlueprint

def default_website_blueprint(company_name: str, activity_description: str) -> Dict[str, Any]:
    bp = WebsiteBlueprint(
        hero_title=f"Putujte bezbrižno uz {company_name}",
        hero_subtitle="Pažljivo odabrani aranžmani, sigurna rezervacija i podrška na svakom koraku vašeg putovanja.",
        theme_color="ocean",
        navbar_links=["O nama", "Naša ponuda", "First i Last minute", "Kontakt"],
        show_search_bar=True,
        show_first_last_minute=True,
        about_title=f"O agenciji {company_name}",
        about_text=activity_description or f"{company_name} je pouzdana turistička agencija specijalizovana za organizaciju letovanja, zimovanja i individualnih putovanja.",
        show_faq=True,
        faq_items=[
            FaqItem(
                question="Da li je moguće plaćanje aranžmana na rate?",
                answer="Da, rezervacija se potvrđuje uplatom avansa, dok se ostatak iznosa može platiti na rate pre polaska na put."
            ),
            FaqItem(
                question="Kako dobijam putnički vaučer i ugovor o putovanju?",
                answer="Odmah nakon evidentirane rezervacije i avansa izdajemo zvaničnu potvrdu o putovanju i putnički vaučer."
            ),
        ],
        show_footer=True,
        contact_phone="+381 11 555 333",
        contact_email="rezervacije@agencija.rs",
        contact_address="Knez Mihailova, Beograd"
    )
    return bp.model_dump()

def design_agency_website(
    company_name: str,
    activity_description: str,
    current_website: Optional[Dict[str, Any]],
    user_message: str
) -> Dict[str, Any]:
    base_site = current_website or default_website_blueprint(company_name, activity_description)

    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=20_000),
    )

    system_prompt = f"""
Ti si specijalizovani Web UI Architect Sub-Agent za turističke agencije.
Pomažeš vlasniku agencije "{company_name}" (opis: {activity_description}) da kroz razgovor oblikuje svoj javni sajt.

Trenutna konfiguracija sajta (JSON):
{base_site}

Pravila ponašanja:
1. Pažljivo ažuriraj polja u `website` na osnovu zahteva korisnika (navigacija `navbar_links`, `show_faq`, `faq_items`, `show_footer`, `show_first_last_minute`, `theme_color`, `about_text`, kontakt podaci).
2. Ako korisnik prvi put traži sajt i nije pomenuo FAQ, donju navigaciju (footer) ili boju sajta, u polju `reply` potvrdi šta si postavio i ljubazno ga pitaj da li želi da doda FAQ sekciju (česta pitanja putnika), donju navigaciju sa PIB-om i kontaktom, ili da promeni paletu boja (morsko plava, smaragdna, zlatna).
3. U `suggested_quick_replies` uvek vrati 3 do 4 konkretna kratka odgovora koje vlasnik može da klikne jednim potezom.
4. Kada uključuješ `show_faq = True` a `faq_items` je prazan, obavezno popuni 3 korisna pitanja i odgovora za putnike.
"""

    for model_name in DESIGNER_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=WebDesignerTurnOutput,
                    temperature=0.3,
                ),
            )
            parsed = WebDesignerTurnOutput.model_validate_json(response.text)
            return parsed.model_dump()
        except Exception:
            continue

    # Pametni lokalni fallback za brze dugmiće i najčešće komande
    site = dict(base_site)
    msg = user_message.lower()
    questions_to_ask = []

    if "navigacij" in msg and ":" in user_message:
        after_colon = user_message.split(":", 1)[-1]
        links = [x.strip(" .") for x in after_colon.split(",") if x.strip(" .")]
        if links:
            site["navbar_links"] = links

    if "faq" in msg or "pitanj" in msg:
        site["show_faq"] = True
        if not site.get("faq_items"):
            site["faq_items"] = [
                {"question": "Kako funkcioniše plaćanje na rate?", "answer": "Uplaćuje se avans pri rezervaciji, a ostatak najkasnije 15 dana pre polaska."},
                {"question": "Da li je putno osiguranje uključeno u cenu?", "answer": "Putno zdravstveno osiguranje možete ugovoriti direktno u agenciji uz aranžman."},
                {"question": "Kada dobijam putnički vaučer?", "answer": "Vaučer se izdaje odmah nakon evidentirane rezervacije."}
            ]
    else:
        questions_to_ask.append("FAQ sekciju sa čestim pitanjima putnika")

    if "donj" in msg or "footer" in msg or "futer" in msg:
        site["show_footer"] = True
    elif not site.get("show_footer"):
        questions_to_ask.append("donju navigaciju (Footer) sa PIB-om i kontaktom")

    if "first" in msg or "last" in msg:
        site["show_first_last_minute"] = True

    if "smaragd" in msg or "zelen" in msg:
        site["theme_color"] = "emerald"
    elif "zlat" in msg or "narandz" in msg:
        site["theme_color"] = "amber"
    elif "indigo" in msg or "ljubic" in msg:
        site["theme_color"] = "indigo"
    elif "plav" in msg or "morsk" in msg:
        site["theme_color"] = "ocean"

    if "bez faq" in msg or "ukloni faq" in msg:
        site["show_faq"] = False

    if questions_to_ask:
        reply = (
            f"Postavio sam strukturu sajta za {company_name} sa navigacijom ({', '.join(site['navbar_links'])}) i pretragom destinacija. "
            f"Da li želiš da uključimo i {' kao i '.join(questions_to_ask)}, ili da izaberemo drugu boju sajta?"
        )
    else:
        reply = f"Ažurirao sam izgled i sekcije sajta za {company_name}. Klikni na dugme iznad da otvoriš javni sajt i vidiš izmene uživo."

    return {
        "reply": reply,
        "suggested_quick_replies": [
            "Dodaj FAQ sekciju",
            "Dodaj donju navigaciju (Footer)",
            "Uključi First i Last minute",
            "Boja: Smaragdna",
        ],
        "website": site
    }
