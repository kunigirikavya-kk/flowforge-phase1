from datetime import datetime, timezone

from app.workers.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=3)
def execute_workflow_task(self, execution_id: int):
    """Finish a persisted execution record.

    The API persists the execution (and its published version reference) before
    dispatch, so the worker can always recover authoritative state from the
    database. Execution, node and side-effect writes go through the same
    ``run_persisted_execution`` path as the synchronous backend.
    """
    from app.api.v1.platform import run_persisted_execution
    from app.database import SessionLocal
    from app.models import Workflow, WorkflowExecution, WorkflowVersion

    with SessionLocal() as db:
        execution = db.get(WorkflowExecution, execution_id)
        if execution is None:
            return {"execution_id": execution_id, "status": "not_found"}
        if execution.status not in ("queued", "running"):
            return {"execution_id": execution_id, "status": execution.status, "skipped": True}

        version = db.get(WorkflowVersion, execution.workflow_version_id)
        if version is None:
            execution.status = "failed"
            execution.error = "Workflow version not found"
            execution.finished_at = datetime.now(timezone.utc)
            db.commit()
            return {"execution_id": execution_id, "status": "failed", "error": execution.error}

        workflow = db.get(Workflow, execution.workflow_id)
        actor_id = workflow.created_by_id if workflow else None
        execution.status = "running"
        execution.started_at = execution.started_at or datetime.now(timezone.utc)
        db.commit()

        run_persisted_execution(
            db,
            execution,
            version.graph_json,
            execution.organization_id,
            dict(execution.context_json or {}),
            actor_id=actor_id,
        )
        db.refresh(execution)
        return {
            "execution_id": execution_id,
            "status": execution.status,
            "error": execution.error,
        }
