from fastapi import APIRouter

router = APIRouter(prefix="/ai", tags=["AI Assistant"])

@router.post("/generate-workflow")
def generate_workflow(payload: dict):
    return {
        "available": False,
        "detail": "AI provider is not configured. Configure an LLM provider credential to enable generation.",
        "draft": None,
    }

@router.post("/explain-workflow")
def explain_workflow(payload: dict):
    return {"available": False, "explanation": "AI provider is not configured."}

@router.post("/analyze-execution")
def analyze_execution(payload: dict):
    return {"available": False, "analysis": "AI provider is not configured."}

@router.post("/suggest-improvements")
def suggest_improvements(payload: dict):
    return {"available": False, "suggestions": ["Configure an AI provider to receive process improvements."]}
