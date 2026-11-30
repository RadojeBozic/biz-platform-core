import io
from datetime import datetime, date, timezone
from typing import Any, Dict, List
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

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

def generate_sef_ubl_xml(company_name: str, pib: str | None, record_data: Dict[str, Any], commission_rate: float = 12.0) -> str:
    draft = generate_sef_invoice_draft(company_name, pib, record_data, commission_rate)
    safe_company = xml_escape(company_name)
    safe_pib = xml_escape(pib or "000000000")
    safe_item = xml_escape(draft["stavka"])
    amount = f"{draft['iznos_za_naplatu']:.2f}"

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:mfin.gov.rs:srbdt:2022</cbc:CustomizationID>
  <cbc:ID>{draft['broj_fakture']}</cbc:ID>
  <cbc:IssueDate>{draft['datum_izdavanja']}</cbc:IssueDate>
  <cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>RSD</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty>
    <cac:Party>
      <cac:PartyName>
        <cbc:Name>{safe_company}</cbc:Name>
      </cac:PartyName>
      <cac:PartyTaxScheme>
        <cbc:CompanyID>RS{safe_pib}</cbc:CompanyID>
        <cac:TaxScheme>
          <cbc:ID>VAT</cbc:ID>
        </cac:TaxScheme>
      </cac:PartyTaxScheme>
    </cac:Party>
  </cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty>
    <cac:Party>
      <cac:PartyName>
        <cbc:Name>Turoperator Principal DOO</cbc:Name>
      </cac:PartyName>
    </cac:Party>
  </cac:AccountingCustomerParty>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="RSD">0.00</cbc:TaxAmount>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="RSD">{amount}</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="RSD">{amount}</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="RSD">{amount}</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="RSD">{amount}</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
  <cac:InvoiceLine>
    <cbc:ID>1</cbc:ID>
    <cbc:InvoicedQuantity unitCode="H87">1</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="RSD">{amount}</cbc:LineExtensionAmount>
    <cac:Item>
      <cbc:Name>{safe_item}</cbc:Name>
    </cac:Item>
    <cac:Price>
      <cbc:PriceAmount currencyID="RSD">{amount}</cbc:PriceAmount>
    </cac:Price>
  </cac:InvoiceLine>
</Invoice>
"""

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

def generate_voucher_pdf_bytes(company_name: str, pib: str | None, record_data: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    putnik = str(record_data.get("ime_prezime") or "Opsta rezervacija")
    pasos = str(record_data.get("broj_pasosa") or "-")
    telefon = str(record_data.get("telefon") or "-")
    destinacija = str(record_data.get("destinacija") or record_data.get("aranzman") or "Turisticki aranzman")
    polazak = str(record_data.get("datum_polaska") or "Po dogovoru")
    rok = str(record_data.get("rok_uplate") or "-")
    cena = _extract_price(record_data)
    avans = float(record_data.get("uplaceni_avans") or 0)
    dug = max(0.0, round(cena - avans, 2))
    vaucer_broj = f"VCH-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}"

    y = height - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, company_name.upper())
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"PIB: {pib or 'Nije unet'} | Datum izdavanja: {datetime.now(timezone.utc).strftime('%d.%m.%Y.')}")

    y -= 35
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, f"POTVRDA O PUTOVANJU / PUTNICKI VAUCER #{vaucer_broj}")
    y -= 12
    c.line(50, y, width - 50, y)

    y -= 30
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "1. PODACI O NOSIOCU UGOVORA (PUTNIKU)")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(65, y, f"Ime i prezime: {putnik}")
    y -= 18
    c.drawString(65, y, f"Broj pasosa: {pasos}   |   Kontakt telefon: {telefon}")

    y -= 32
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "2. DETALJI ARANZMANA")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(65, y, f"Destinacija / Program: {destinacija}")
    y -= 18
    c.drawString(65, y, f"Datum polaska: {polazak}")

    y -= 32
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "3. FINANSIJSKI PREGLED I DINAMIKA UPLATE")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(65, y, f"Ukupna ugovorena cena aranzmana: {cena:.2f} EUR")
    y -= 18
    c.drawString(65, y, f"Uplaceni avans: {avans:.2f} EUR")
    y -= 18
    c.setFont("Helvetica-Bold", 10)
    c.drawString(65, y, f"Preostali iznos za uplatu: {dug:.2f} EUR (Rok uplate: {rok})")

    y -= 45
    c.setFont("Helvetica", 9)
    c.drawString(50, y, "Ovaj dokument predstavlja zvanicnu potvrdu rezervacije i sastavni je deo Ugovora o putovanju.")
    y -= 55
    c.line(50, y, 220, y)
    c.line(width - 220, y, width - 50, y)
    y -= 15
    c.drawString(50, y, "Potpis putnika")
    c.drawString(width - 220, y, "Za turisticku agenciju (M.P.)")

    c.showPage()
    c.save()
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes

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
