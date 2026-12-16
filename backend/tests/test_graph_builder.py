
import fitz
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.api.v1.operations import decide_approval
from app.api.v1.platform import execute_workflow, publish_workflow
from app.database import Base
from app.engine.graph import WorkflowGraph
from app.engine.validator import validate_graph
from app.models import (
    Approval,
    NodeExecution,
    Organization,
    User,
    Workflow,
    WorkflowExecution,
)


def make_db():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_graph_validation_rejects_cycle():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "config": {}},
            {"id": "task", "type": "create_task", "config": {"title": "Test"}},
            {"id": "success", "type": "success", "config": {}},
        ],
        "edges": [
            {"id": "edge-1", "source": "trigger", "target": "task"},
            {"id": "edge-2", "source": "task", "target": "trigger"},
            {"id": "edge-3", "source": "task", "target": "success"},
        ],
    }
    assert "Unsupported cycles are not allowed" in WorkflowGraph(graph).validate()
    assert any("Unsupported cycles" in error for error in validate_graph(graph))


def test_graph_validation_rejects_invalid_connection_and_missing_config():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "config": {}},
            {"id": "task", "type": "create_task", "config": {"title": ""}},
            {"id": "success", "type": "success", "config": {}},
        ],
        "edges": [
            {"id": "edge-1", "source": "missing", "target": "task"},
            {"id": "edge-2", "source": "task", "target": "task"},
        ],
    }
    errors = validate_graph(graph)
    assert any("existing nodes" in error for error in errors)
    assert any("Self connection" in error for error in errors)
    assert any("task title" in error for error in errors)


def test_publish_and_execute_employee_onboarding_graph():
    db = make_db()
    org = Organization(name="Test Organization", slug="test-organization")
    db.add(org)
    db.flush()
    user = User(
        email="manager@example.test",
        full_name="Test Manager",
        password_hash="not-used",
        role="manager",
        is_active=True,
        organization_id=org.id,
    )
    db.add(user)
    db.flush()
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
            {"id": "task", "type": "create_task", "name": "Onboarding", "config": {"title": "Complete onboarding"}},
            {"id": "approval", "type": "manager_approval", "name": "Approval", "config": {}},
            {"id": "success", "type": "success", "name": "Success", "config": {}},
        ],
        "edges": [
            {"id": "edge-1", "source": "trigger", "target": "task"},
            {"id": "edge-2", "source": "task", "target": "approval"},
            {"id": "edge-3", "source": "approval", "target": "success"},
        ],
    }
    workflow = Workflow(
        name="Employee Onboarding",
        description="Demo",
        organization_id=org.id,
        created_by_id=user.id,
        status="draft",
        graph_json=graph,
        tags=[],
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)

    published = publish_workflow(workflow.id, user, db)
    assert published["published"] is True
    assert published["version"] == 1

    executed = execute_workflow(workflow.id, None, user, db)
    assert executed["status"] in {"waiting", "completed"}
    assert "duration_seconds" in executed


@pytest.mark.parametrize(
    ("decision", "expected_terminal", "forbidden_terminal"),
    [
        ("approved", "success", "rejected"),
        ("rejected", "rejected", "success"),
    ],
)
def test_invoice_approval_is_persisted_and_resumes_to_correct_terminal(
    tmp_path, decision, expected_terminal, forbidden_terminal
):
    invoice_path = tmp_path / "invoice.pdf"
    document = fitz.open()
    document.new_page().insert_text((72, 72), "INVOICE # INV-900\nTotal: USD 62500.00")
    document.save(invoice_path)
    document.close()
    db = make_db()
    org = Organization(name="Invoice Org", slug=f"invoice-org-{decision}")
    db.add(org)
    db.flush()
    user = User(
        email=f"{decision}@example.test",
        full_name="Invoice Manager",
        password_hash="not-used",
        role="manager",
        is_active=True,
        organization_id=org.id,
    )
    db.add(user)
    db.flush()
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger", "config": {}},
            {"id": "extract", "type": "pdf_extraction", "config": {"path": str(invoice_path)}},
            {
                "id": "threshold",
                "type": "business_rule",
                "config": {
                    "rule": {
                        "operator": "greater_than",
                        "left": "${invoice.amount}",
                        "right": 50000,
                    }
                },
            },
            {"id": "approval", "type": "manager_approval", "config": {}},
            {"id": "success", "type": "success", "config": {}},
            {"id": "rejected", "type": "failure", "config": {}},
        ],
        "edges": [
            {"source": "trigger", "target": "extract"},
            {"source": "extract", "target": "threshold"},
            {"source": "threshold", "target": "approval", "branch": "true"},
            {"source": "threshold", "target": "success", "branch": "false"},
            {"source": "approval", "target": "success", "branch": "approved"},
            {"source": "approval", "target": "rejected", "branch": "rejected"},
        ],
    }
    workflow = Workflow(
        name="Invoice Processing",
        description="Invoice approval",
        organization_id=org.id,
        created_by_id=user.id,
        status="draft",
        graph_json=graph,
        tags=[],
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)

    publish_workflow(workflow.id, user, db)
    execution_result = execute_workflow(workflow.id, None, user, db)
    assert execution_result["status"] == "waiting"
    execution = db.get(WorkflowExecution, execution_result["id"])
    assert execution.context_json["invoice"]["amount"] == 62500.0
    approval = db.scalar(select(Approval).where(Approval.execution_id == execution.id))
    assert approval.status == "pending"

    decision_result = decide_approval(approval.id, decision, "Reviewed", user, db)

    assert decision_result["status"] == decision
    assert decision_result["execution_status"] == "completed"
    node_statuses = {
        node.node_id: node.status
        for node in db.scalars(select(NodeExecution).where(
            NodeExecution.execution_id == execution.id
        )).all()
    }
    assert node_statuses["approval"] == "completed"
    assert node_statuses[expected_terminal] == "completed"
    assert forbidden_terminal not in node_statuses
