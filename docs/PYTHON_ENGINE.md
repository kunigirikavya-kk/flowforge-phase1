# Python Workflow Engine

The engine (`backend/app/engine/`) is a pure-Python, ORM-free execution core:
the same executor runs inside the FastAPI request (sync backend) and inside
the Celery worker (async backend).

## Components

| Module | Responsibility |
|---|---|
| `graph.py` | `WorkflowGraph` — builds a NetworkX directed graph from workflow JSON; validates trigger/terminal nodes, detects cycles, finds unreachable nodes |
| `validator.py` | `validate_graph(graph) -> list[str]` — structural (edges reference existing nodes, no self-connections, single trigger) + per-node config checks |
| `executor.py` | `WorkflowExecutor.execute(graph, context, completed_node_outputs, approval_decisions)` — async topological execution with overall timeout, branch routing and resume |
| `conditions.py` | `if_else` / `business_rule` predicates → `"true"` / `"false"` branches |
| `context.py` | `ExecutionContext` — dotted keys, `${node.field}` interpolation |
| `registry.py` | `NodeRegistry`, `BaseNodePlugin`, `NodeResult(output, branch, effects)` |
| `plugins.py` + `builtin_plugins.py` | Node implementations |

## Execution semantics

1. Trigger node seeds the context (`workflow_id`, `execution_id`, inputs).
2. Nodes execute in topological order; each output becomes
   `context[node_id.field]` and is referenced in configs as `${task.task_title}`.
3. `if_else` / `business_rule` choose a branch; the other branch is skipped.
4. `manager_approval` returns `status="waiting"`; the persistence layer creates
   the `Approval` row plus an approver notification and the execution pauses.
   After `POST /approvals/{id}/approve|reject`, execution resumes with all
   completed node outputs replayed (no duplicate side effects).
5. `success` / `failure` / `end` are terminal nodes.
6. Side effects are declarative: plugins return
   `NodeResult(effects=[{"kind": "task", ...}])` and the persistence layer
   writes `tasks` / `notifications` rows atomically with execution state.
7. Errors are captured per node and fail the execution with `error` set; the
   executor enforces a per-run timeout.

## Node catalog

`manual_trigger` · `create_task` · `send_notification` · `transform_data` ·
`delay` · `if_else` · `business_rule` · `pdf_extraction` · `csv_processing` ·
`excel_processing` · `manager_approval` · `success` · `failure` · `end`

The Streamlit builder catalog is verified against the registry by a test, so a
new plugin with a matching `NODE_GROUPS` entry is automatically covered.

## Adding a node type

```python
from app.engine.registry import BaseNodePlugin, NodeResult, registry
from app.engine.context import ExecutionContext

class Sluginvite(BaseNodePlugin):
    node_type = "sla_check"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        breached = context.get("task.minutes_open", 0) > config.get("limit", 60)
        return NodeResult(
            output={"breached": breached},
            branch="true" if breached else "false",
            effects=[{"kind": "notification", "title": "SLA breached"}] if breached else None,
        )

registry.register(SlaCheckPlugin())
```

Then wire it into the Streamlit catalog (`NODE_GROUPS`) and add tests.

## Concurrency helpers

`backend/app/modules/concurrency.py`:
`gather_async` (concurrent I/O), `fetch_urls`, thread pools for blocking I/O
and process pools for CPU-bound work. Benchmark
(`backend/scripts/concurrency_benchmark.py`): 100 tasks — sequential ≈ 1.85 s
vs asyncio ≈ 0.03 s.

## Distributed execution

Set `EXECUTION_BACKEND=celery` (Redis broker). The API persists a `queued`
execution and `app/workers/workflow_tasks.py::execute_workflow_task` finishes
it through the shared persistence path — identical records either way, with
retries (exponential backoff + jitter, 3 attempts).
