from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models import Approval, Integration, Task, User, Workflow, WorkflowExecution, WorkflowTemplate

templates_router = APIRouter(prefix="/templates", tags=["Templates"])
integrations_router = APIRouter(prefix="/integrations", tags=["Integrations"])
analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])

TEMPLATES = [
    ("Employee Onboarding", "Create tasks and approvals for a new employee", "Onboarding"),
    ("Employee Offboarding", "Revoke access and complete exit tasks", "Offboarding"),
    ("Leave Request Approval", "Submit, review and approve leave", "HR"),
    ("Purchase Request Approval", "Approval workflow for purchases", "Finance"),
    ("Invoice Processing", "Validate and route supplier invoices", "Finance"),
    ("Expense Reimbursement", "Submit and reimburse expenses", "Finance"),
    ("IT Support Ticket", "Route and resolve support requests", "IT"),
    ("Customer Onboarding", "Verify and activate a customer", "Sales"),
    ("Document Verification", "Review documents through an approval", "Operations"),
    ("Scheduled Business Reporting", "Generate reports on a schedule", "Reporting"),
]

@templates_router.get("")
def list_templates(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stored = db.scalars(select(WorkflowTemplate)).all()
    if stored:
        return [{"id": t.id, "name": t.name, "description": t.description, "category": t.category} for t in stored]
    return [
        {"id": i + 1, "name": name, "description": description, "category": category}
        for i, (name, description, category) in enumerate(TEMPLATES)
    ]

@templates_router.post("/{template_id}/instantiate")
def instantiate_template(
    template_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    index = template_id - 1
    if index < 0 or index >= len(TEMPLATES):
        raise HTTPException(404, "Template not found")
    name, description, category = TEMPLATES[index]
    graph = {
        "nodes": [
            {
                "id": "trigger", "type": "manual_trigger", "name": "Manual Trigger",
                "position": {"x": 0, "y": 0}, "config": {},
            },
            {
                "id": "task", "type": "create_task", "name": "Create Task",
                "position": {"x": 200, "y": 0}, "config": {"title": name},
            },
            {
                "id": "approval", "type": "manager_approval", "name": "Manager Approval",
                "position": {"x": 400, "y": 0}, "config": {},
            },
            {"id": "success", "type": "success", "name": "Success", "position": {"x": 600, "y": 0}, "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "task"},
            {"id": "e2", "source": "task", "target": "approval"},
            {"id": "e3", "source": "approval", "target": "success"},
        ],
    }
    workflow = Workflow(
        name=name, description=description, category=category,
        organization_id=user.organization_id, created_by_id=user.id,
        graph_json=graph,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return {"id": workflow.id, "name": workflow.name, "status": workflow.status}

@integrations_router.get("")
def list_integrations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Integration).where(Integration.organization_id == user.organization_id)).all()

@integrations_router.post("")
def create_integration(payload: dict, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    integration = Integration(
        organization_id=user.organization_id,
        name=payload["name"],
        integration_type=payload["integration_type"],
        config_json={
            k: v for k, v in payload.get("config", {}).items()
            if k not in ("password", "api_key", "token", "secret")
        },
        enabled=payload.get("enabled", True),
    )
    db.add(integration)
    db.commit()
    db.refresh(integration)
    return integration

@integrations_router.delete("/{integration_id}")
def delete_integration(
    integration_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    integration = db.get(Integration, integration_id)
    if integration is None or integration.organization_id != user.organization_id:
        raise HTTPException(404, "Integration not found")
    db.delete(integration)
    db.commit()
    return {"detail": "Integration deleted"}

@analytics_router.get("/overview")
def analytics_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = user.organization_id
    total_workflows = db.scalar(select(func.count()).select_from(Workflow).where(Workflow.organization_id == org)) or 0
    executions = db.scalars(select(WorkflowExecution).where(WorkflowExecution.organization_id == org)).all()
    successful = sum(1 for item in executions if item.status == "completed")
    failed = sum(1 for item in executions if item.status == "failed")
    assigned_tasks = db.scalar(
        select(func.count()).select_from(Task).where(
            Task.organization_id == org,
            Task.assignee_id == user.id,
            Task.status != "completed",
        )
    ) or 0
    pending_approvals = db.scalar(
        select(func.count()).select_from(Approval).where(
            Approval.organization_id == org, Approval.status == "pending",
        )
    ) or 0
    return {
        "total_workflows": total_workflows,
        "total_executions": len(executions),
        "successful_executions": successful,
        "failed_executions": failed,
        "assigned_tasks": assigned_tasks,
        "pending_approvals": pending_approvals,
        "workflow_success_rate": round(successful / len(executions) * 100, 2) if executions else 0,
    }
