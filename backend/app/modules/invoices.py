import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.modules.documents import process_document


@dataclass
class InvoiceExtraction:
    invoice_number: str | None
    vendor: str | None
    invoice_date: str | None
    amount: Decimal | None
    confidence: dict[str, str]
    extracted_text: str

def extract_invoice(path: str | Path) -> InvoiceExtraction:
    document = process_document(path)
    return extract_invoice_text(document.text)


def extract_invoice_text(text: str) -> InvoiceExtraction:
    compact = " ".join(text.split())
    number_match = re.search(r"(?:invoice(?:\s*(?:no|number|#))?)[\s:#]*([A-Za-z0-9-]+)", compact, re.I)
    vendor_match = re.search(r"(?:vendor|from)[\s:]+([A-Z][A-Za-z0-9 &.,'-]{2,40})", compact)
    date_match = re.search(r"(?:date|issued)[\s:]+(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", compact, re.I)
    amount_match = re.search(
        r"(?:total|amount due|grand total)[\s:$]*(?:USD|EUR|GBP)?[\s]*"
        r"([0-9][0-9,]*\.[0-9]{2})",
        compact,
        re.I,
    )
    amount = None
    if amount_match:
        try:
            amount = Decimal(amount_match.group(1).replace(",", ""))
        except InvalidOperation:
            amount = None
    return InvoiceExtraction(
        invoice_number=number_match.group(1) if number_match else None,
        vendor=vendor_match.group(1).strip() if vendor_match else None,
        invoice_date=date_match.group(1) if date_match else None,
        amount=amount,
        confidence={
            "invoice_number": "extracted" if number_match else "missing",
            "vendor": "extracted" if vendor_match else "missing",
            "invoice_date": "extracted" if date_match else "missing",
            "amount": "extracted" if amount is not None else "missing",
        },
        extracted_text=text,
    )
