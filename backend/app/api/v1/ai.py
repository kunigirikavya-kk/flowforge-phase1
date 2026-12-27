from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/ai", tags=["AI Assistant"])

UNAVAILABLE = "AI provider is not configured. Configure an LLM provider credential to enable this feature."


@router.post("/generate-workflow")
def generate_workflow(payload: dict, user: User = Depends(get_current_user)):
    return {"available": False, "detail": UNAVAILABLE, "draft": None}


@router.post("/explain-workflow")
def explain_workflow(payload: dict, user: User = Depends(get_current_user)):
    return {"available": False, "explanation": UNAVAILABLE}


@router.post("/analyze-execution")
def analyze_execution(payload: dict, user: User = Depends(get_current_user)):
    return {"available": False, "analysis": UNAVAILABLE}


@router.post("/suggest-improvements")
def suggest_improvements(payload: dict, user: User = Depends(get_current_user)):
    return {"available": False, "suggestions": [UNAVAILABLE]}
