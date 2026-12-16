from pathlib import Path

import fitz

from app.engine.builtin_plugins import PdfExtractionPlugin
from app.engine.context import ExecutionContext
from app.modules.invoices import extract_invoice


def test_invoice_extraction_marks_uncertain_fields(tmp_path: Path):
    path = tmp_path / "synthetic_invoice.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "INVOICE # SYN-001\nVendor: Synthetic Supplies Ltd\n"
        "Date: 2026-12-10\nTotal: USD 1250.50",
    )
    document.save(path)
    document.close()
    result = extract_invoice(path)
    assert result.invoice_number == "SYN-001"
    assert result.amount is not None
    assert str(result.amount) == "1250.50"
    assert result.confidence["vendor"] in ("extracted", "missing")


def test_pdf_plugin_exposes_numeric_amount_for_workflow_rules(tmp_path: Path):
    path = tmp_path / "invoice.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "INVOICE # INV-500\nVendor: Example Supplier\nTotal: USD 62500.25")
    document.save(path)
    document.close()
    context = ExecutionContext()

    import asyncio

    result = asyncio.run(PdfExtractionPlugin().execute({"path": str(path)}, context))

    assert context.get("invoice.amount") == 62500.25
    assert isinstance(context.get("invoice.amount"), float)
    assert result.output["invoice"]["amount"] == 62500.25
