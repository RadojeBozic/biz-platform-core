from datetime import datetime, date, timezone
from typing import Any, Dict, List

def _extract_price(record_data: Dict[str, Any]) -> float:
    for key in ["cena_aranzmana", "ukupna_cena", "cena", "iznos", "price"]:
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
    destinacija = record_data.get("destinacija") or record_data.get("aranzman") or "Turistički aranžman"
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
    putnik = record_data.get("ime_prezime") or "Nije naveden (opšta rezervacija)"
    pasos = record_data.get("broj_pasosa") or "-"
    destinacija = record_data.get("destinacija") or record_data.get("aranzman") or "Nije navedena"
    polazak = record_data.get("datum_polaska") or "Po dogovoru"
    sezona = record_data.get("tip_sezone") or "Turistički aranžman"
    cena = _extract_price(record_data)
    avans = float(record_data.get("uplaceni_avans") or 0)
    dug = max(0.0, round(cena - avans, 2))
    vaucer_broj = f"VCH-{datetime.now(timezone.utc).strftime('%y%m%d%H%M')}"

    return (
        f"POTVRDA O PUTOVANJU / PUTNIČKI VAUČER ({vaucer_broj})\n"
        f"Organizator / Subagent: {company_name}\n"
        f"--------------------------------------------------\n"
        f"Nosilac ugovora (Putnik): {putnik} (Pasoš: {pasos})\n"
        f"Destinacija: {destinacija}\n"
        f"Program / Sezona: {sezona}\n"
        f"Datum polaska: {polazak}\n"
        f"Ukupna ugovorena cena: {cena:.2f} EUR\n"
        f"Uplaćeni avans: {avans:.2f} EUR | Preostalo za uplatu: {dug:.2f} EUR\n"
        f"--------------------------------------------------\n"
        f"Napomena: Ovaj vaučer služi kao potvrda rezervacije i sastavni je deo Ugovora o putovanju."
    )

def audit_passenger_installments(passenger_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    danas = date.today()
    rezultati = []
    ukupan_dug = 0.0
    kriticnih = 0

    for rec in passenger_records:
        ime = rec.get("ime_prezime", "Nepoznat putnik")
        dest = rec.get("aranzman") or rec.get("destinacija") or "-"
        ukupno = float(rec.get("ukupna_cena") or 0)
        avans = float(rec.get("uplaceni_avans") or 0)
        dug = max(0.0, round(ukupno - avans, 2))
        ukupan_dug = round(ukupan_dug + dug, 2)

        rok_str = rec.get("rok_uplate")
        status = "ISPLAĆENO"
        dana_do_roka = None

        if dug > 0:
            if rok_str:
                try:
                    rok_dt = datetime.strptime(rok_str, "%Y-%m-%d").date()
                    dana_do_roka = (rok_dt - danas).days
                    if dana_do_roka < 0:
                        status = f"KASNI ({abs(dana_do_roka)} dana)"
                        kriticnih += 1
                    elif dana_do_roka <= 15:
                        status = f"DOSPEVA USKORO ({dana_do_roka} dana)"
                        kriticnih += 1
                    else:
                        status = f"U ROKU ({dana_do_roka} dana)"
                except ValueError:
                    status = "DUG AKTIVAN (proveri datum)"
            else:
                status = "DUG AKTIVAN (nije unet rok)"

        rezultati.append({
            "ime_prezime": ime,
            "telefon": rec.get("telefon", "-"),
            "aranzman": dest,
            "ukupna_cena": ukupno,
            "uplaceni_avans": avans,
            "preostali_dug": dug,
            "rok_uplate": rok_str or "-",
            "status": status
        })

    return {
        "ukupno_putnika": len(rezultati),
        "kriticnih_uplata": kriticnih,
        "ukupan_preostali_dug": ukupan_dug,
        "stavke": rezultati
    }
