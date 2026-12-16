from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class ExecutionContext:
    values: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)

    def get(self, path: str, default: Any = None) -> Any:
        value: Any = self.values
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return deepcopy(value)

    def set(self, path: str, value: Any) -> None:
        parts = path.split(".")
        target = self.values
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = deepcopy(value)

    def record_event(self, event: str, node_id: str, **details: Any) -> None:
        self.events.append({"event": event, "node_id": node_id, **details})

    @contextmanager
    def node_scope(self, node_id: str) -> Iterator["ExecutionContext"]:
        self.record_event("node_enter", node_id)
        try:
            yield self
        finally:
            self.record_event("node_exit", node_id)
