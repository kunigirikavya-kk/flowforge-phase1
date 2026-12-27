"""Celery execution task: runs persisted executions through the shared path."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import (
    NodeExecution,
    Organization,
    Task,
    User,
    Workflow,
    WorkflowExecution,
    WorkflowVersion,
)
from app.workers.workflow_tasks import execute_workflow_task

GRAPH = {
    "nodes": [
        {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
        {
            "id": "task", "type": "create_task", "name": "Task",
            "config": {"title": "Worker-created task"},
        },
        {"id": "done", "type": "success", "name": "Done", "config": {}},
    ],
    "edges": [
        {"id": "e1", "source": "trigger", "target": "task"},
        {"id": "e2", "source": "task", "target": "done"},
    ],
}


@pytest.fixture()
def worker_env(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("app.database.SessionLocal", TestingSession)

    db = TestingSession()
    org = Organization(name="Worker Org", slug="worker-org")
    db.add(org)
    db.flush()
    user = User(
        email="owner@example.com", full_name="Owner", role="admin",
        password_hash="not-used", organization_id=org.id, is_active=True,
    )
    db.add(user)
    db.flush()
    workflow = Workflow(
        name="Worker Workflow", description="Celery", organization_id=org.id,
        created_by_id=user.id, status="published", graph_json=GRAPH, tags=[],
    )
    db.add(workflow)
    db.flush()
    version = WorkflowVersion(
        organization_id=org.id, workflow_id=workflow.id, version=1,
        graph_json=GRAPH, is_published=True,
    )
    db.add(version)
    db.flush()
    execution = WorkflowExecution(
        organization_id=org.id, workflow_id=workflow.id,
        workflow_version_id=version.id, status="queued", trigger_type="manual",
        context_json={},
    )
    db.add(execution)
    db.commit()
    ids = {"execution": execution.id, "workflow": workflow.id, "org": org.id}
    db.close()
    yield TestingSession, ids
    engine.dispose()


def test_worker_completes_queued_execution(worker_env):
    TestingSession, ids = worker_env
    result = execute_workflow_task.apply(args=(ids["execution"],)).get()
    assert result["status"] == "completed"
    assert result["error"] is None

    db = TestingSession()
    execution = db.get(WorkflowExecution, ids["execution"])
    assert execution.status == "completed"
    assert execution.finished_at is not None
    nodes = db.scalars(select(NodeExecution).where(
        NodeExecution.execution_id == ids["execution"]
    )).all()
    assert {node.node_id for node in nodes} == {"task", "done"}
    tasks = db.scalars(select(Task).where(Task.organization_id == ids["org"])).all()
    assert len(tasks) == 1 and tasks[0].title == "Worker-created task"
    db.close()


def test_worker_skips_terminal_executions(worker_env):
    TestingSession, ids = worker_env
    db = TestingSession()
    execution = db.get(WorkflowExecution, ids["execution"])
    execution.status = "completed"
    db.commit()
    db.close()

    result = execute_workflow_task.apply(args=(ids["execution"],)).get()
    assert result["skipped"] is True
    assert result["status"] == "completed"


def test_worker_fails_cleanly_when_version_missing(worker_env):
    TestingSession, ids = worker_env
    db = TestingSession()
    execution = db.get(WorkflowExecution, ids["execution"])
    execution.workflow_version_id = 99999
    db.commit()
    db.close()

    result = execute_workflow_task.apply(args=(ids["execution"],)).get()
    assert result["status"] == "failed"
    assert "version" in result["error"].lower()

    db = TestingSession()
    execution = db.get(WorkflowExecution, ids["execution"])
    assert execution.status == "failed"
    assert execution.error is not None
    db.close()
