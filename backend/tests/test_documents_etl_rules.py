from pathlib import Path

import pandas as pd

from app.modules.documents import process_document
from app.modules.etl import batch_process, clean_and_normalize
from app.modules.rules import evaluate_rule, invoice_requires_approval


def test_excel_document_processing(tmp_path: Path):
    path = tmp_path / "sample.xlsx"
    frame = pd.DataFrame({"vendor": ["Synthetic Ltd"], "amount": [125.50]})
    frame.to_excel(path, index=False)
    result = process_document(path)
    assert "Synthetic Ltd" in result.text
    assert result.sha256

def test_etl_clean_and_batches():
    frame = pd.DataFrame({"name": ["  Alice  ", "Alice"], "amount": [10, 10]})
    cleaned = clean_and_normalize(frame, ["name", "amount"])
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["name"] == "Alice"
    batches = list(batch_process(pd.DataFrame({"id": range(5)}), batch_size=2))
    assert [len(batch) for batch in batches] == [2, 2, 1]

def test_structured_business_rules():
    context = {"invoice": {"amount": 1500}}
    rule = {"and": [
        {"operator": "greater_than", "left": "${invoice.amount}", "right": 1000},
        {"operator": "is_empty", "left": "${invoice.approved_by}", "right": None},
    ]}
    assert evaluate_rule(rule, context) is True
    assert invoice_requires_approval(context) is True
