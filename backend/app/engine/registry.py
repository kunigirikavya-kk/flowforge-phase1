from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class NodeResult:
    output: dict[str, Any]
    branch: str | None = None
    # Side effects are declarative records the persistence layer applies in the
    # same transaction as execution state (for example creating a Task row).
    effects: list[dict[str, Any]] | None = None

class BaseNodePlugin(ABC):
    node_type: str

    @abstractmethod
    async def execute(self, config: dict, context: Any) -> NodeResult:
        raise NotImplementedError

class NodeRegistry:
    def __init__(self):
        self._plugins: dict[str, BaseNodePlugin] = {}

    def register(self, plugin: BaseNodePlugin) -> None:
        self._plugins[plugin.node_type] = plugin

    def register_type(self, node_type: str, plugin: BaseNodePlugin) -> None:
        plugin.node_type = node_type
        self.register(plugin)

    def get(self, node_type: str) -> BaseNodePlugin | None:
        return self._plugins.get(node_type)

    def types(self) -> tuple[str, ...]:
        return tuple(sorted(self._plugins))

registry = NodeRegistry()
