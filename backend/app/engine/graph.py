from dataclasses import dataclass
from typing import Iterable

import networkx as nx


@dataclass(frozen=True)
class GraphNode:
    id: str
    type: str
    config: dict
    name: str = ""

class WorkflowGraph:
    def __init__(self, graph: dict):
        self.graph = graph
        self.nx_graph = nx.DiGraph()
        self.nodes = {}
        for raw in graph.get("nodes", []):
            node = GraphNode(
                id=str(raw["id"]),
                type=str(raw.get("type", "")),
                config=dict(raw.get("config", raw.get("configuration", {}))),
                name=str(raw.get("name", raw.get("display_name", raw["id"]))),
            )
            self.nodes[node.id] = node
            self.nx_graph.add_node(node.id, node=node)
        for edge in graph.get("edges", graph.get("connections", [])):
            source = str(edge["source"])
            target = str(edge["target"])
            config = dict(edge.get("config", {}))
            branch = edge.get("branch", config.get("branch"))
            self.nx_graph.add_edge(
                source,
                target,
                config=config,
                branch=branch,
            )

    def validate(self) -> list[str]:
        errors = []
        if not self.nodes:
            return ["Workflow must contain at least one node"]
        missing_sources = [node for node in self.nx_graph if node not in self.nodes]
        if missing_sources:
            errors.append("Graph contains unknown nodes")
        if not nx.is_directed_acyclic_graph(self.nx_graph):
            errors.append("Unsupported cycles are not allowed")
        trigger_nodes = [
            node for node in self.nodes.values()
            if node.type.endswith("_trigger") or node.type == "trigger"
        ]
        terminal_nodes = [
            node for node in self.nodes.values()
            if node.type in {"success", "failure", "end"}
        ]
        if not trigger_nodes:
            errors.append("Workflow must contain a trigger node")
        if not terminal_nodes:
            errors.append("Workflow must contain a terminal node")
        if trigger_nodes:
            reachable = set()
            for trigger in trigger_nodes:
                reachable.update(nx.descendants(self.nx_graph, trigger.id))
                reachable.add(trigger.id)
            unreachable = set(self.nodes) - reachable
            if unreachable:
                errors.append("Unreachable nodes: " + ", ".join(sorted(unreachable)))
        for node_id in self.nx_graph.nodes:
            if not node_id:
                errors.append("Every node must have a unique identifier")
        return errors

    def topological_order(self) -> list[str]:
        if not nx.is_directed_acyclic_graph(self.nx_graph):
            raise ValueError("Cannot sort a workflow containing cycles")
        return list(nx.topological_sort(self.nx_graph))

    def outgoing(self, node_id: str) -> Iterable[str]:
        return self.nx_graph.successors(node_id)
