from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse

from app.api.dependencies import get_current_user
from app.models import User
from app.modules.documents import process_document, find_duplicate_documents
from app.modules.invoices import extract_invoice
from app.modules.rules import evaluate_rule
import shutil

router = APIRouter(prefix="/python", tags=["Python Automation"])
UPLOAD_DIR = Path("runtime/uploads")

@router.post("/documents/process")
def process_uploaded_document(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = UPLOAD_DIR / Path(file.filename or "document").name
    with destination.open("wb") as handle:
        shutil.copyfileobj(file.file, handle)
    try:
        result = process_document(destination)
    except (FileNotFoundError, ValueError, OSError) as exc:
        raise HTTPException(422, str(exc))
    return {
        "path": str(destination),
        "suffix": result.suffix,
        "size_bytes": result.size_bytes,
        "sha256": result.sha256,
        "text_preview": result.text[:5000],
        "metadata": result.metadata,
    }

@router.post("/invoices/extract")
def extract_uploaded_invoice(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = UPLOAD_DIR / Path(file.filename or "invoice").name
    with destination.open("wb") as handle:
        shutil.copyfileobj(file.file, handle)
    try:
        result = extract_invoice(destination)
    except (FileNotFoundError, ValueError, OSError) as exc:
        raise HTTPException(422, str(exc))
    return {
        "invoice_number": result.invoice_number,
        "vendor": result.vendor,
        "invoice_date": result.invoice_date,
        "amount": str(result.amount) if result.amount is not None else None,
        "confidence": result.confidence,
        "text_preview": result.extracted_text[:5000],
    }

@router.post("/rules/evaluate")
def evaluate(payload: dict, user: User = Depends(get_current_user)):
    try:
        return {"matched": evaluate_rule(payload["rule"], payload.get("context", {}))}
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc))
