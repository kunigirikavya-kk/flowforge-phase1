"""Plugin side effects: tasks and notifications must persist durably."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.api.v1.operations import decide_approval
from app.api.v1.platform import execute_workflow, publish_workflow
from app.database import Base
from app.models import (
    Approval,
    Notification,
    Organization,
    Task,
    User,
    Workflow,
)


def make_db():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


@pytest.fixture()
def seeded_db():
    db = make_db()
    org = Organization(name="Effect Org", slug="effect-org")
    db.add(org)
    db.flush()
    manager = User(
        email="manager@example.com", full_name="Manager", role="manager",
        password_hash="not-used", organization_id=org.id, is_active=True,
    )
    db.add(manager)
    db.flush()
    db.commit()
    yield db, org, manager
    db.close()


def make_workflow(db, org, manager, graph):
    workflow = Workflow(
        name="Effects Workflow", description="Side effects", organization_id=org.id,
        created_by_id=manager.id, status="draft", graph_json=graph, tags=[],
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


def test_task_and_notification_nodes_persist_rows(seeded_db):
    db, org, manager = seeded_db
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
            {
                "id": "task", "type": "create_task", "name": "Task",
                "config": {"title": "Provision laptop", "priority": "high",
                           "description": "Prepare hardware for the new hire"},
            },
            {
                "id": "notify", "type": "send_notification", "name": "Notify",
                "config": {"title": "Onboarding started", "message": "Laptop requested"},
            },
            {"id": "done", "type": "success", "name": "Done", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "task"},
            {"id": "e2", "source": "task", "target": "notify"},
            {"id": "e3", "source": "notify", "target": "done"},
        ],
    }
    workflow = make_workflow(db, org, manager, graph)
    assert publish_workflow(workflow.id, manager, db)["published"] is True
    result = execute_workflow(workflow.id, None, manager, db)
    assert result["status"] == "completed"

    tasks = db.scalars(select(Task).where(Task.organization_id == org.id)).all()
    assert len(tasks) == 1
    assert tasks[0].title == "Provision laptop"
    assert tasks[0].priority == "high"
    assert tasks[0].assignee_id == manager.id
    assert tasks[0].status == "pending"

    notifications = db.scalars(select(Notification).where(
        Notification.organization_id == org.id
    )).all()
    titles = {item.title for item in notifications}
    assert "Onboarding started" in titles


def test_approval_waiting_notifies_approver_and_resume_does_not_duplicate_effects(seeded_db):
    db, org, manager = seeded_db
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
            {
                "id": "task", "type": "create_task", "name": "Task",
                "config": {"title": "Create accounts"},
            },
            {"id": "approval", "type": "manager_approval", "name": "Approval", "config": {}},
            {"id": "done", "type": "success", "name": "Done", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "task"},
            {"id": "e2", "source": "task", "target": "approval"},
            {"id": "e3", "source": "approval", "target": "done"},
        ],
    }
    workflow = make_workflow(db, org, manager, graph)
    publish_workflow(workflow.id, manager, db)
    first = execute_workflow(workflow.id, None, manager, db)
    assert first["status"] == "waiting"

    approval = db.scalar(select(Approval).where(Approval.execution_id == first["id"]))
    assert approval is not None and approval.status == "pending"
    approval_notes = db.scalars(select(Notification).where(
        Notification.title == "Approval required"
    )).all()
    assert len(approval_notes) == 1
    assert approval_notes[0].user_id == manager.id

    decide_approval(approval.id, "approved", None, manager, db)

    tasks = db.scalars(select(Task).where(Task.organization_id == org.id)).all()
    assert len(tasks) == 1, "task side effect must not duplicate after resume"
    approval_notes = db.scalars(select(Notification).where(
        Notification.title == "Approval required"
    )).all()
    assert len(approval_notes) == 1


def test_notification_effect_can_target_specific_user(seeded_db):
    db, org, manager = seeded_db
    member = User(
        email="member@example.com", full_name="Member", role="employee",
        password_hash="not-used", organization_id=org.id, is_active=True,
    )
    db.add(member)
    db.commit()
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
            {
                "id": "notify", "type": "send_notification", "name": "Notify",
                "config": {"title": "Direct", "message": "Hi", "user_id": member.id},
            },
            {"id": "done", "type": "success", "name": "Done", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "trigger", "target": "notify"},
            {"id": "e2", "source": "notify", "target": "done"},
        ],
    }
    workflow = make_workflow(db, org, manager, graph)
    publish_workflow(workflow.id, manager, db)
    result = execute_workflow(workflow.id, None, manager, db)
    assert result["status"] == "completed"

    notifications = db.scalars(select(Notification).where(
        Notification.title == "Direct"
    )).all()
    assert len(notifications) == 1
    assert notifications[0].user_id == member.id
    assert notifications[0].message == "Hi"


def test_invalid_effect_payloads_are_ignored_safely(seeded_db):
    db, org, manager = seeded_db
    from app.api.v1.platform import apply_execution_effect

    apply_execution_effect(db, {"kind": "task", "title": "   "}, org.id)
    apply_execution_effect(db, {"kind": "task", "title": "Okay", "priority": "urgent"}, org.id)
    apply_execution_effect(db, {"kind": "notification", "title": ""}, org.id)
    apply_execution_effect(db, {"kind": "unknown"}, org.id)
    db.commit()

    tasks = db.scalars(select(Task)).all()
    assert len(tasks) == 1
    assert tasks[0].priority == "medium", "invalid priority falls back to medium"
    assert db.scalars(select(Notification)).all() == []

