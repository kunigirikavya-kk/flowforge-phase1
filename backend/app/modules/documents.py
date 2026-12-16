import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import fitz
import openpyxl

MAX_FILE_BYTES = 25 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".xlsx", ".xls", ".csv", ".json"}

@dataclass
class DocumentResult:
    path: str
    suffix: str
    size_bytes: int
    sha256: str
    text: str = ""
    metadata: dict | None = None

def validate_document(path: str | Path) -> Path:
    resolved = Path(path).resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Document not found: {resolved}")
    if resolved.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ValueError(f"Unsupported document type: {resolved.suffix}")
    if resolved.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Document exceeds the 25 MB processing limit")
    return resolved

def document_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def process_document(path: str | Path) -> DocumentResult:
    resolved = validate_document(path)
    text = ""
    metadata = {}
    suffix = resolved.suffix.lower()
    if suffix == ".pdf":
        with fitz.open(resolved) as pdf:
            metadata = dict(pdf.metadata or {})
            text = "\n".join(page.get_text() for page in pdf)
    elif suffix == ".xlsx" or suffix == ".xls":
        workbook = openpyxl.load_workbook(resolved, read_only=True, data_only=True)
        sheet_text = []
        for sheet in workbook.worksheets:
            sheet_text.extend(str(cell.value) for row in sheet.iter_rows() for cell in row if cell.value is not None)
        text = "\n".join(sheet_text)
        metadata = {"sheet_names": workbook.sheetnames}
    elif suffix == ".csv":
        text = resolved.read_text(encoding="utf-8", errors="replace")
    elif suffix == ".json":
        parsed = json.loads(resolved.read_text(encoding="utf-8"))
        text = json.dumps(parsed, indent=2)
    return DocumentResult(
        path=str(resolved),
        suffix=suffix,
        size_bytes=resolved.stat().st_size,
        sha256=document_hash(resolved),
        text=text,
        metadata=metadata,
    )

def find_duplicate_documents(paths: list[str | Path]) -> list[list[str]]:
    groups: dict[str, list[str]] = {}
    for path in paths:
        try:
            item = process_document(path)
            groups.setdefault(item.sha256, []).append(item.path)
        except (FileNotFoundError, ValueError, OSError):
            continue
    return [group for group in groups.values() if len(group) > 1]
