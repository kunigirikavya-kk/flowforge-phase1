from app.engine.validator import validate_graph


def test_accepts_valid_dag():
    graph = {
        "nodes": [
            {"id": "trigger", "type": "manual_trigger"},
            {"id": "approval", "type": "manager_approval"},
            {"id": "success", "type": "success"},
        ],
        "edges": [
            {"source": "trigger", "target": "approval"},
            {"source": "approval", "target": "success"},
        ],
    }
    assert validate_graph(graph) == []

def test_rejects_cycle():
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
    assert "Unsupported cycles are not allowed" in validate_graph(graph)
