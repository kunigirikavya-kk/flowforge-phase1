import asyncio

from app.engine.builtin_plugins import (
    BusinessRulePlugin,
    CsvProcessingPlugin,
    ExcelProcessingPlugin,
    PdfExtractionPlugin,
)
from app.engine.conditions import evaluate_condition
from app.engine.context import ExecutionContext
from app.engine.registry import BaseNodePlugin, NodeResult, registry


class PassThroughPlugin(BaseNodePlugin):
    node_type = "transform_data"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(output={"transformed": True, "mapping": config.get("mapping", {})})

class TaskPlugin(BaseNodePlugin):
    node_type = "create_task"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(output={"task_title": config.get("title", "Automation task"), "status": "pending"})

class ApprovalPlugin(BaseNodePlugin):
    node_type = "manager_approval"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(output={"approval_required": True, "status": "waiting"})

class NotificationPlugin(BaseNodePlugin):
    node_type = "send_notification"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(output={"notification_sent": True, "title": config.get("title", "FlowForge notification")})

class ConditionPlugin(BaseNodePlugin):
    node_type = "if_else"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        matched = evaluate_condition(config.get("rule", {"operator": "is_true", "left": True}), context.values)
        return NodeResult(output={"matched": matched}, branch="true" if matched else "false")

class DelayPlugin(BaseNodePlugin):
    node_type = "delay"
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        await asyncio.sleep(float(config.get("seconds", 0)))
        return NodeResult(output={"delayed_seconds": float(config.get("seconds", 0))})

class TerminalPlugin(BaseNodePlugin):
    async def execute(self, config: dict, context: ExecutionContext) -> NodeResult:
        return NodeResult(output={"terminal": True})

def register_builtin_plugins() -> None:
    registry.register(PassThroughPlugin())
    registry.register(TaskPlugin())
    registry.register(ApprovalPlugin())
    registry.register(NotificationPlugin())
    registry.register(ConditionPlugin())
    registry.register(DelayPlugin())
    registry.register(PdfExtractionPlugin())
    registry.register(CsvProcessingPlugin())
    registry.register(ExcelProcessingPlugin())
    registry.register(BusinessRulePlugin())
    for type_name in ("success", "failure", "end"):
        plugin = TerminalPlugin()
        registry.register_type(type_name, plugin)

register_builtin_plugins()
