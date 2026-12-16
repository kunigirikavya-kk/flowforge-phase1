import asyncio
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database import get_db
from app.engine.executor import WorkflowExecutor
from app.engine.registry import registry
from app.engine.validator import validate_graph
from app.models import (
    Approval,
    NodeExecution,
    User,
    Workflow,
    WorkflowExecution,
    WorkflowVersion,
)

router = APIRouter(tags=["Platform"])

@router.get("/workflow-node-types")
def workflow_node_types(user: User = Depends(get_current_user)):
    types = list(registry.types())
    if "manual_trigger" not in types:
        types.insert(0, "manual_trigger")
    return {"node_types": types}

@router.post("/workflows/{workflow_id}/validate")
def validate_workflow(workflow_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    errors = validate_graph(workflow.graph_json)
    return {"valid": not errors, "errors": errors}

@router.post("/workflows/{workflow_id}/publish")
def publish_workflow(
    workflow_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    errors = validate_graph(workflow.graph_json)
    if errors:
        raise HTTPException(422, {"detail": "Workflow validation failed", "errors": errors})
    latest = db.scalar(select(WorkflowVersion).where(
        WorkflowVersion.workflow_id == workflow_id
    ).order_by(WorkflowVersion.version.desc()))
    version_number = (latest.version + 1) if latest else 1
    version = WorkflowVersion(
        workflow_id=workflow_id, organization_id=user.organization_id,
        version=version_number, graph_json=dict(workflow.graph_json),
        is_published=True, published_at=datetime.now(timezone.utc),
    )
    db.add(version)
    workflow.status = "active"
    db.commit()
    db.refresh(version)
    return {"id": version.id, "version": version.version, "published": True}

@router.post("/workflows/{workflow_id}/duplicate")
def duplicate_workflow(
    workflow_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    copy = Workflow(
        name=f"{workflow.name} Copy", description=workflow.description,
        organization_id=user.organization_id, created_by_id=user.id,
        department_id=workflow.department_id, category=workflow.category,
        graph_json=dict(workflow.graph_json), tags=list(workflow.tags or []),
        status="draft",
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    return copy

@router.post("/workflows/{workflow_id}/archive")
def archive_workflow(
    workflow_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    workflow.status = "archived"
    db.commit()
    return {"id": workflow.id, "status": "archived"}

@router.get("/workflows/{workflow_id}/versions")
def workflow_versions(workflow_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    versions = db.scalars(select(WorkflowVersion).where(
        WorkflowVersion.workflow_id == workflow_id
    ).order_by(WorkflowVersion.version.desc())).all()
    return [
        {"id": v.id, "version": v.version, "is_published": v.is_published, "published_at": v.published_at}
        for v in versions
    ]

@router.post("/workflows/{workflow_id}/execute")
def execute_workflow(
    workflow_id: int,
    idempotency_key: str | None = Query(default=None),
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    workflow = db.get(Workflow, workflow_id)
    if workflow is None or workflow.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow not found")
    if idempotency_key:
        existing = db.scalar(select(WorkflowExecution).where(
            WorkflowExecution.organization_id == user.organization_id,
            WorkflowExecution.idempotency_key == idempotency_key,
        ))
        if existing:
            return {"id": existing.id, "status": existing.status, "idempotent": True}
    version = db.scalar(select(WorkflowVersion).where(
        WorkflowVersion.workflow_id == workflow_id,
        WorkflowVersion.is_published.is_(True),
    ).order_by(WorkflowVersion.version.desc()))
    if version is None:
        raise HTTPException(409, "Workflow has no published version")
    execution = WorkflowExecution(
        organization_id=user.organization_id, workflow_id=workflow_id,
        workflow_version_id=version.id, status="running", trigger_type="manual",
        context_json={}, idempotency_key=idempotency_key,
        started_at=datetime.now(timezone.utc),
    )
    db.add(execution)
    db.flush()
    started_monotonic = time.monotonic()
    _run_and_persist_execution(
        db,
        execution,
        version.graph_json,
        user,
        {"workflow_id": workflow_id, "execution_id": execution.id},
    )
    db.refresh(execution)
    duration_seconds = round(time.monotonic() - started_monotonic, 4)
    return {
        "id": execution.id,
        "status": execution.status,
        "error": execution.error,
        "duration_seconds": duration_seconds,
    }


def _run_and_persist_execution(
    db: Session,
    execution: WorkflowExecution,
    graph: dict,
    user: User,
    initial_context: dict,
    completed_node_outputs: dict[str, dict] | None = None,
    approval_decisions: dict[str, str] | None = None,
) -> None:
    try:
        result = asyncio.run(WorkflowExecutor(timeout_seconds=300).execute(
            graph,
            initial_context,
            completed_node_outputs=completed_node_outputs,
            approval_decisions=approval_decisions,
        ))
    except Exception as exc:
        execution.status = "failed"
        execution.error = str(exc)
        execution.finished_at = datetime.now(timezone.utc)
        db.commit()
        return

    execution.context_json = result.context.values
    execution.error = None
    now = datetime.now(timezone.utc)
    for node in graph.get("nodes", []):
        node_id = str(node.get("id", ""))
        node_type = str(node.get("type", ""))
        if node_type.endswith("trigger") or node_id not in result.node_outputs:
            continue
        output = result.node_outputs[node_id]
        node_waiting = output.get("status") == "waiting"
        node_execution = db.scalar(select(NodeExecution).where(
            NodeExecution.execution_id == execution.id,
            NodeExecution.node_id == node_id,
        ))
        if node_execution is None:
            node_execution = NodeExecution(
                organization_id=user.organization_id,
                execution_id=execution.id,
                node_id=node_id,
                node_type=node_type,
                input_json=node.get("config", node.get("configuration", {})),
                started_at=now,
            )
            db.add(node_execution)
        node_execution.status = "waiting" if node_waiting else "completed"
        node_execution.output_json = output
        node_execution.finished_at = None if node_waiting else now

        if node_waiting:
            pending = db.scalar(select(Approval).where(
                Approval.execution_id == execution.id,
                Approval.node_id == node_id,
                Approval.status == "pending",
            ))
            if pending is None:
                approver = db.scalar(select(User).where(
                    User.organization_id == user.organization_id,
                    User.role.in_(["admin", "manager"]),
                ).order_by(User.id))
                if approver is None:
                    node_execution.status = "failed"
                    node_execution.error = "No manager or admin is available to approve this workflow."
                    node_execution.finished_at = now
                    execution.status = "failed"
                    execution.error = node_execution.error
                    execution.finished_at = now
                    db.commit()
                    return
                db.add(Approval(
                    organization_id=user.organization_id,
                    execution_id=execution.id,
                    node_id=node_id,
                    approver_id=approver.id,
                    status="pending",
                    deadline_at=now.replace(hour=23, minute=59),
                ))

    execution.status = result.status
    execution.finished_at = None if result.status == "waiting" else now
    db.commit()


def resume_workflow_execution(db: Session, execution: WorkflowExecution, user: User) -> None:
    if execution.status != "waiting":
        raise HTTPException(409, "Workflow execution is not waiting for approval")
    version = db.get(WorkflowVersion, execution.workflow_version_id)
    if version is None or version.organization_id != user.organization_id:
        raise HTTPException(404, "Workflow version not found")

    context = dict(execution.context_json or {})
    decisions = dict(context.get("_flowforge_approval_decisions", {}))
    approved_nodes = db.scalars(select(Approval).where(
        Approval.execution_id == execution.id,
        Approval.status.in_(["approved", "rejected"]),
    )).all()
    decisions.update({item.node_id: item.status for item in approved_nodes})
    context["_flowforge_approval_decisions"] = decisions
    existing_nodes = db.scalars(select(NodeExecution).where(
        NodeExecution.execution_id == execution.id,
        NodeExecution.status == "completed",
    )).all()
    completed_outputs = {node.node_id: node.output_json for node in existing_nodes}
    _run_and_persist_execution(
        db,
        execution,
        version.graph_json,
        user,
        context,
        completed_node_outputs=completed_outputs,
        approval_decisions=decisions,
    )

@router.get("/executions")
def list_executions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(WorkflowExecution).where(
        WorkflowExecution.organization_id == user.organization_id
    ).order_by(WorkflowExecution.created_at.desc())).all()

@router.get("/executions/{execution_id}")
def get_execution(execution_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    execution = db.get(WorkflowExecution, execution_id)
    if execution is None or execution.organization_id != user.organization_id:
        raise HTTPException(404, "Execution not found")
    return execution

@router.get("/executions/{execution_id}/nodes")
def execution_nodes(execution_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    execution = db.get(WorkflowExecution, execution_id)
    if execution is None or execution.organization_id != user.organization_id:
        raise HTTPException(404, "Execution not found")
    return db.scalars(select(NodeExecution).where(NodeExecution.execution_id == execution_id)).all()

@router.get("/executions/{execution_id}/logs")
def execution_logs(execution_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    execution = db.get(WorkflowExecution, execution_id)
    if execution is None or execution.organization_id != user.organization_id:
        raise HTTPException(404, "Execution not found")
    nodes = db.scalars(select(NodeExecution).where(
        NodeExecution.execution_id == execution_id
    ).order_by(NodeExecution.started_at)).all()
    duration = None
    if execution.started_at and execution.finished_at:
        duration = round((execution.finished_at - execution.started_at).total_seconds(), 4)
    return {
        "execution_id": execution.id,
        "status": execution.status,
        "error": execution.error,
        "context": execution.context_json,
        "duration_seconds": duration,
        "nodes": [
            {
                "node_id": node.node_id,
                "node_type": node.node_type,
                "status": node.status,
                "input": node.input_json,
                "output": node.output_json,
                "error": node.error,
                "started_at": node.started_at,
                "finished_at": node.finished_at,
            }
            for node in nodes
        ],
    }

@router.post("/executions/{execution_id}/retry")
def retry_execution(
    execution_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    execution = db.get(WorkflowExecution, execution_id)
    if execution is None or execution.organization_id != user.organization_id:
        raise HTTPException(404, "Execution not found")
    workflow = db.get(Workflow, execution.workflow_id)
    if workflow is None:
        raise HTTPException(404, "Workflow not found")
    return execute_workflow(
        workflow_id=workflow.id,
        idempotency_key=None,
        user=user,
        db=db,
    )

@router.post("/executions/{execution_id}/cancel")
def cancel_execution(
    execution_id: int,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    execution = db.get(WorkflowExecution, execution_id)
    if execution is None or execution.organization_id != user.organization_id:
        raise HTTPException(404, "Execution not found")
    execution.status = "cancelled"
    execution.finished_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": execution.id, "status": execution.status}
