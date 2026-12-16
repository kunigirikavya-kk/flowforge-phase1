from app.workers.celery_app import celery_app

@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=3)
def execute_workflow_task(self, execution_id: int):
    # Execution creation is persisted through the API. Workers can recover and resume
    # execution records without storing authoritative state only in memory.
    return {"execution_id": execution_id, "status": "persistent-state-ready"}
