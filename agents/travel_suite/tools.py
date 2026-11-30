from datetime import datetime, timezone
from typing import Any, Dict

def _extract_price(record_data: Dict[str, Any]) -> float:
    for key in ["cena_aranzmana", "cena", "iznos", "price"]:
        if key in record_data and record_data[key] is not None:
            try:
                return float(record_data[key])
            except (ValueError, TypeError):
                pass
    for val in record_data.values():
        if isinstance(val, (int, float)):
            return float(val)
    return 0.0

def calculate_subagent_commission(record_data: Dict[str, Any], commission_rate: float = 12.0) -> Dict[str, Any]:
    bruto = _extract_price(record_data)
    zarada_agencije = round(bruto * (commission_rate / 100.0), 2)
    neto_principalu = round(bruto - zarada_agencije, 2)
    return {
        "bruto_cena_aranzmana": bruto,
        "stopa_provizije_procenat": commission_rate,
        "zarada_subagenta": zarada_agencije,
        "neto_uplata_turoperatoru": neto_principalu,
        "poreska_napomena": "Subagentska provizija se fakturiše turoperatoru (principalu) u skladu sa ugovorom o subagenturi."
    }

def generate_sef_invoice_draft(company_name: str, pib: str | None, record_data: Dict[str, Any], commission_rate: float = 12.0) -> Dict[str, Any]:
    calc = calculate_subagent_commission(record_data, commission_rate)
    destinacija = record_data.get("destinacija") or record_data.get("naziv_aranzmana") or "Turistički aranžman"
    datum = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    broj_fakture = f"SEF-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}"
    return {
        "broj_fakture": broj_fakture,
        "datum_izdavanja": datum,
        "izdavalac": company_name,
        "pib_izdavaoca": pib or "Nije unet",
        "stavka": f"Subagentska provizija ({commission_rate}%) za prodaju aranžmana: {destinacija}",
        "iznos_za_naplatu": calc["zarada_subagenta"],
        "valuta": "EUR / RSD po srednjem kursu NBS na dan fakturisanja",
        "status": "SPREMNO_ZA_SEF_SLANJE"
    }

def generate_travel_voucher(company_name: str, record_data: Dict[str, Any]) -> str:
    destinacija = record_data.get("destinacija", "Nije navedena")
    polazak = record_data.get("datum_polaska", "Po dogovoru")
    sezona = record_data.get("tip_sezone", "Turistički aranžman")
    cena = _extract_price(record_data)
    vaucer_broj = f"VCH-{datetime.now(timezone.utc).strftime('%y%m%d%H%M')}"

    return (
        f"POTVRDA O PUTOVANJU / PUTNIČKI VAUČER ({vaucer_broj})\n"
        f"Organizator / Subagent: {company_name}\n"
        f"--------------------------------------------------\n"
        f"Destinacija: {destinacija}\n"
        f"Program / Sezona: {sezona}\n"
        f"Datum polaska: {polazak}\n"
        f"Ukupna ugovorena cena aranžmana: {cena:.2f}\n"
        f"--------------------------------------------------\n"
        f"Napomena: Ovaj vaučer služi kao potvrda rezervacije i sastavni je deo Ugovora o putovanju i Opštih uslova putovanja."
    )
