import asyncio
from dataclasses import dataclass
from typing import Any

import app.engine.plugins  # noqa: F401
from app.engine.context import ExecutionContext
from app.engine.graph import WorkflowGraph
from app.engine.registry import NodeResult, registry


@dataclass
class ExecutionResult:
    status: str
    context: ExecutionContext
    node_outputs: dict[str, dict[str, Any]]
    effects: list[dict[str, Any]]

class WorkflowExecutor:
    def __init__(self, registry_instance=None, timeout_seconds: float = 300):
        self.registry = registry_instance or registry
        self.timeout_seconds = timeout_seconds

    async def execute(
        self,
        graph: dict,
        initial_context: dict | None = None,
        completed_node_outputs: dict[str, dict[str, Any]] | None = None,
        approval_decisions: dict[str, str] | None = None,
    ) -> ExecutionResult:
        workflow = WorkflowGraph(graph)
        errors = workflow.validate()
        if errors:
            raise ValueError("; ".join(errors))
        context = ExecutionContext(deepcopy_dict(initial_context or {}))
        node_outputs = deepcopy_dict(completed_node_outputs or {})
        decisions = approval_decisions or {}

        async def run_nodes():
            executed_nodes: set[str] = set()
            effects: list[dict[str, Any]] = []
            for node_id in workflow.topological_order():
                node = workflow.nodes[node_id]
                incoming = list(workflow.nx_graph.in_edges(node_id, data=True))

                def edge_is_active(source: str, edge: dict) -> bool:
                    source_branch = node_outputs.get(source, {}).get("_flowforge_branch")
                    outgoing = list(workflow.nx_graph.out_edges(source, data=True))
                    has_branch_labels = any(item.get("branch") is not None for _, _, item in outgoing)
                    if has_branch_labels:
                        return edge.get("branch") == source_branch
                    return True

                if incoming and not any(
                    source in executed_nodes
                    and edge_is_active(source, edge)
                    for source, _, edge in incoming
                ):
                    continue
                if not incoming and not (node.type.endswith("_trigger") or node.type == "trigger"):
                    continue

                if node.type.endswith("_trigger") or node.type == "trigger":
                    node_outputs[node_id] = {"triggered": True}
                    executed_nodes.add(node_id)
                    continue
                if node_id in node_outputs:
                    executed_nodes.add(node_id)
                    continue

                if node.type == "manager_approval" and node_id in decisions:
                    decision = decisions[node_id]
                    result = NodeResult(
                        output={"approval_required": True, "status": decision, "decision": decision},
                        branch=decision,
                    )
                else:
                    plugin = self.registry.get(node.type)
                    if plugin is None:
                        raise LookupError(f"No plugin registered for node type: {node.type}")
                    with context.node_scope(node_id):
                        result = await asyncio.wait_for(
                            plugin.execute(node.config, context),
                            timeout=self.timeout_seconds,
                        )

                output = dict(result.output)
                if result.branch is not None:
                    output["_flowforge_branch"] = result.branch
                if result.effects:
                    effects.extend(result.effects)
                node_outputs[node_id] = output
                for key, value in result.output.items():
                    context.set(f"{node_id}.{key}", value)
                executed_nodes.add(node_id)
                if output.get("status") == "waiting":
                    return ExecutionResult("waiting", context, node_outputs, effects)
            return ExecutionResult("completed", context, node_outputs, effects)

        return await asyncio.wait_for(run_nodes(), timeout=self.timeout_seconds)

def deepcopy_dict(value: dict) -> dict:
    from copy import deepcopy
    return deepcopy(value)
