from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models import Approval, NodeExecution, Notification, Task, User, WorkflowExecution

tasks_router = APIRouter(prefix="/tasks", tags=["Tasks"])
approvals_router = APIRouter(prefix="/approvals", tags=["Approvals"])
notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])

@tasks_router.get("")
def list_tasks(
    scope: str = Query(default="assigned", pattern="^(assigned|all)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Task).where(Task.organization_id == user.organization_id)
    if scope == "all":
        if user.role not in ("admin", "manager"):
            raise HTTPException(403, "Insufficient permissions")
    else:
        query = query.where(Task.assignee_id == user.id)
    return db.scalars(query.order_by(Task.created_at.desc())).all()

@tasks_router.post("")
def create_task(payload: dict, user: User = Depends(require_roles("admin", "manager")), db: Session = Depends(get_db)):
    task = Task(
        organization_id=user.organization_id,
        title=payload["title"],
        description=payload.get("description"),
        priority=payload.get("priority", "medium"),
        assignee_id=payload.get("assignee_id"),
        due_at=datetime.fromisoformat(payload["due_at"]) if payload.get("due_at") else None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task

@tasks_router.get("/{task_id}")
def get_task(task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None or task.organization_id != user.organization_id:
        raise HTTPException(404, "Task not found")
    return task

@tasks_router.post("/{task_id}/complete")
def complete_task(task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None or task.organization_id != user.organization_id:
        raise HTTPException(404, "Task not found")
    if task.assignee_id not in (None, user.id) and user.role not in ("admin", "manager"):
        raise HTTPException(403, "You cannot complete this task")
    task.status = "completed"
    db.commit()
    return {"id": task.id, "status": task.status}

@approvals_router.get("")
def list_approvals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Approval).where(
        Approval.organization_id == user.organization_id,
        Approval.approver_id == user.id,
    ).order_by(Approval.created_at.desc())).all()

def decide_approval(approval_id: int, decision: str, comments: str | None, user: User, db: Session):
    # Lock the approval row so two concurrent decisions cannot both resume the
    # same execution.
    approval = db.scalar(select(Approval).where(Approval.id == approval_id).with_for_update())
    if approval is None or approval.organization_id != user.organization_id:
        raise HTTPException(404, "Approval not found")
    if approval.approver_id != user.id and user.role not in ("admin",):
        raise HTTPException(403, "Unauthorized approval decision")
    if approval.status != "pending":
        raise HTTPException(409, "Approval decision already recorded")
    execution = db.get(WorkflowExecution, approval.execution_id)
    node = db.scalar(select(NodeExecution).where(
        NodeExecution.execution_id == approval.execution_id,
        NodeExecution.node_id == approval.node_id,
    ))
    if execution is None or execution.status != "waiting" or node is None or node.status != "waiting":
        raise HTTPException(409, "Workflow execution is not waiting at this approval")
    approval.status = decision
    approval.comments = comments
    approval.decided_at = datetime.now(timezone.utc)
    db.commit()
    from app.api.v1.platform import resume_workflow_execution

    resume_workflow_execution(db, execution, user)
    return {
        "id": approval.id,
        "status": approval.status,
        "execution_status": execution.status,
    }

@approvals_router.post("/{approval_id}/approve")
def approve(approval_id: int, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return decide_approval(approval_id, "approved", payload.get("comments"), user, db)

@approvals_router.post("/{approval_id}/reject")
def reject(approval_id: int, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return decide_approval(approval_id, "rejected", payload.get("comments"), user, db)

@notifications_router.get("")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Notification).where(
        Notification.organization_id == user.organization_id,
        Notification.user_id == user.id,
    ).order_by(Notification.created_at.desc())).all()

@notifications_router.patch("/{notification_id}/read")
def read_notification(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notification = db.get(Notification, notification_id)
    if notification is None or notification.organization_id != user.organization_id or notification.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    notification.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": notification.id, "read": True}
