from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models import User, Workflow
from app.schemas import WorkflowCreate, WorkflowRead, WorkflowUpdate

router = APIRouter(prefix="/workflows", tags=["Workflows"])

@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = Workflow(
        name=payload.name,
        description=payload.description,
        organization_id=user.organization_id,
        created_by_id=user.id,
        graph_json=payload.graph_json or {},
        category=payload.category,
        tags=payload.tags or [],
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow

@router.get("", response_model=list[WorkflowRead])
def list_workflows(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Workflow)
        .where(Workflow.organization_id == user.organization_id)
        .order_by(Workflow.created_at.desc())
    ).all()

@router.get("/{workflow_id}", response_model=WorkflowRead)
def get_workflow(workflow_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow

@router.patch("/{workflow_id}", response_model=WorkflowRead)
def update_workflow(
    workflow_id: int,
    payload: WorkflowUpdate,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(workflow, field, value)
    db.commit()
    db.refresh(workflow)
    return workflow

@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    workflow_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    db.delete(workflow)
    db.commit()
