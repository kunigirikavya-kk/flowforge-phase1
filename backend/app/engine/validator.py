from collections import defaultdict, deque

import app.engine.plugins  # noqa: F401
from app.engine.registry import registry


def validate_graph(graph: dict) -> list[str]:
    errors = []
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return ["Workflow graph must contain nodes and edges lists"]
    if not nodes:
        return ["Workflow must contain at least one node"]
    by_id = {}
    for node in nodes:
        node_id = node.get("id")
        if not node_id:
            errors.append("Every node must have a unique identifier")
            continue
        if node_id in by_id:
            errors.append(f"Duplicate node identifier: {node_id}")
        by_id[node_id] = node
    adjacency = defaultdict(list)
    indegree = {node_id: 0 for node_id in by_id}
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source not in by_id or target not in by_id:
            errors.append("Every connection must reference existing nodes")
            continue
        adjacency[source].append(target)
        indegree[target] += 1
        if source == target:
            errors.append(f"Self connection is invalid: {source}")
        if edge.get("id") is not None:
            edge_id = str(edge["id"])
            if not edge_id:
                errors.append("Every connection must have a valid identifier")
    supported_types = set(registry.types())
    supported_types.update({"manual_trigger"})
    for node_id, node in by_id.items():
        node_type = str(node.get("type", "")).strip()
        if not node_type:
            errors.append(f"Node '{node_id}' is missing a node type")
        elif node_type not in supported_types:
            errors.append(f"Unsupported node type '{node_type}' on node '{node_id}'")
        config = node.get("config", node.get("configuration", {}))
        if not isinstance(config, dict):
            errors.append(f"Configuration for node '{node_id}' must be an object")
        elif node_type == "create_task" and not str(config.get("title", "")).strip():
            errors.append(f"Node '{node_id}' requires a task title")
        elif node_type == "send_notification" and not str(config.get("title", "")).strip():
            errors.append(f"Node '{node_id}' requires a notification title")
        elif node_type in {"if_else", "business_rule"} and not isinstance(config.get("rule"), dict):
            errors.append(f"Node '{node_id}' requires a structured rule")
        elif (
            node_type in {"pdf_extraction", "csv_processing", "excel_processing"}
            and not str(config.get("path", "")).strip()
        ):
            errors.append(f"Node '{node_id}' requires a file path")
    triggers = [node_id for node_id, node in by_id.items() if str(node.get("type", "")).endswith("trigger")]
    if not triggers:
        errors.append("Workflow must contain a trigger node")
    terminals = [
        node_id for node_id, node in by_id.items()
        if str(node.get("type", "")) in ("success", "failure", "end")
    ]
    if not terminals:
        errors.append("Workflow must contain a terminal node")
    queue = deque([node_id for node_id, degree in indegree.items() if degree == 0])
    visited = 0
    while queue:
        node_id = queue.popleft()
        visited += 1
        for neighbor in adjacency[node_id]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)
    if visited != len(by_id):
        errors.append("Unsupported cycles are not allowed")
    reachable = set(triggers)
    queue = deque(triggers)
    while queue:
        node_id = queue.popleft()
        for neighbor in adjacency[node_id]:
            if neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)
    unreachable = set(by_id) - reachable
    if unreachable:
        errors.append("Unreachable nodes: " + ", ".join(sorted(unreachable)))
    return errors
