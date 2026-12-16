import asyncio

from app.engine.executor import WorkflowExecutor
from app.engine.graph import WorkflowGraph


def test_networkx_parallel_and_topological_execution():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger"},
            {"id": "task", "type": "create_task", "config": {"title": "Verify employee"}},
            {"id": "success", "type": "success"},
        ],
        "edges": [
            {"source": "trigger", "target": "task"},
            {"source": "task", "target": "success"},
        ],
    }
    errors = WorkflowGraph(graph).validate()
    assert errors == []
    order = WorkflowGraph(graph).topological_order()
    assert order.index("trigger") < order.index("task") < order.index("success")
    result = asyncio.run(WorkflowExecutor(timeout_seconds=5).execute(graph, {"employee": {"name": "Demo"}}))
    assert result.status == "completed"
    assert result.node_outputs["task"]["status"] == "pending"

def test_cycle_is_rejected():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger"},
            {"id": "task", "type": "create_task"},
            {"id": "success", "type": "success"},
        ],
        "edges": [
            {"source": "trigger", "target": "task"},
            {"source": "task", "target": "trigger"},
            {"source": "task", "target": "success"},
        ],
    }
    assert "Unsupported cycles are not allowed" in WorkflowGraph(graph).validate()


def test_executor_routes_invoice_branches_and_resumes_approval():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger"},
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
            {"id": "approval", "type": "manager_approval"},
            {"id": "success", "type": "success"},
            {"id": "rejected", "type": "failure"},
        ],
        "edges": [
            {"source": "trigger", "target": "threshold"},
            {"source": "threshold", "target": "approval", "branch": "true"},
            {"source": "threshold", "target": "success", "branch": "false"},
            {"source": "approval", "target": "success", "branch": "approved"},
            {"source": "approval", "target": "rejected", "branch": "rejected"},
        ],
    }

    low = asyncio.run(WorkflowExecutor(timeout_seconds=5).execute(
        graph, {"invoice": {"amount": 50000}}
    ))
    assert low.status == "completed"
    assert "success" in low.node_outputs
    assert "approval" not in low.node_outputs

    waiting = asyncio.run(WorkflowExecutor(timeout_seconds=5).execute(
        graph, {"invoice": {"amount": 50000.01}}
    ))
    assert waiting.status == "waiting"
    assert "success" not in waiting.node_outputs
    prior_outputs = {
        node_id: output for node_id, output in waiting.node_outputs.items()
        if node_id != "approval"
    }

    approved = asyncio.run(WorkflowExecutor(timeout_seconds=5).execute(
        graph,
        waiting.context.values,
        completed_node_outputs=prior_outputs,
        approval_decisions={"approval": "approved"},
    ))
    rejected = asyncio.run(WorkflowExecutor(timeout_seconds=5).execute(
        graph,
        waiting.context.values,
        completed_node_outputs=prior_outputs,
        approval_decisions={"approval": "rejected"},
    ))
    assert approved.status == rejected.status == "completed"
    assert "success" in approved.node_outputs and "rejected" not in approved.node_outputs
    assert "rejected" in rejected.node_outputs and "success" not in rejected.node_outputs
