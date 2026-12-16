from app.engine.context import ExecutionContext
from app.engine.registry import BaseNodePlugin, NodeResult
from app.modules.documents import process_document
from app.modules.etl import clean_and_normalize, export_csv, extract_csv, extract_excel
from app.modules.invoices import extract_invoice_text
from app.modules.rules import evaluate_rule


class PdfExtractionPlugin(BaseNodePlugin):
    node_type = "pdf_extraction"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        result = process_document(config["path"])
        invoice = extract_invoice_text(result.text)
        amount = float(invoice.amount) if invoice.amount is not None else None
        context.set("document.text", result.text)
        context.set("document.metadata", result.metadata or {})
        context.set("invoice", {
            "number": invoice.invoice_number,
            "vendor": invoice.vendor,
            "date": invoice.invoice_date,
            "amount": amount,
            "confidence": invoice.confidence,
        })
        return NodeResult(output={
            "text": result.text,
            "sha256": result.sha256,
            "invoice": context.get("invoice"),
        })

class CsvProcessingPlugin(BaseNodePlugin):
    node_type = "csv_processing"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        frame = extract_csv(config["path"])
        frame = clean_and_normalize(frame, config.get("required_columns"))
        output = config.get("output")
        if output:
            export_csv(frame, output)
        return NodeResult(output={"row_count": len(frame), "output": output})

class ExcelProcessingPlugin(BaseNodePlugin):
    node_type = "excel_processing"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        frame = extract_excel(config["path"], config.get("sheet_name", 0))
        frame = clean_and_normalize(frame, config.get("required_columns"))
        return NodeResult(output={"row_count": len(frame), "columns": frame.columns.tolist()})

class BusinessRulePlugin(BaseNodePlugin):
    node_type = "business_rule"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        matched = evaluate_rule(config["rule"], context.values)
        return NodeResult(output={"matched": matched}, branch="true" if matched else "false")
