from datetime import datetime
from typing import Any


def _resolve(value: Any, context: dict) -> Any:
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        path = value[2:-1].strip().split(".")
        current: Any = context
        for part in path:
            if not isinstance(current, dict) or part not in current:
                return None
            current = current[part]
        return current
    return value

def evaluate_condition(rule: dict, context: dict) -> bool:
    if "and" in rule:
        return all(evaluate_condition(item, context) for item in rule["and"])
    if "or" in rule:
        return any(evaluate_condition(item, context) for item in rule["or"])
    if "not" in rule:
        return not evaluate_condition(rule["not"], context)
    operator = rule.get("operator")
    left = _resolve(rule.get("left"), context)
    right = _resolve(rule.get("right"), context)
    if operator == "equals":
        return left == right
    if operator == "not_equals":
        return left != right
    if operator == "greater_than":
        return float(left) > float(right)
    if operator == "greater_than_or_equal":
        return float(left) >= float(right)
    if operator == "less_than":
        return float(left) < float(right)
    if operator == "less_than_or_equal":
        return float(left) <= float(right)
    if operator == "contains":
        return str(right) in str(left)
    if operator == "starts_with":
        return str(left).startswith(str(right))
    if operator == "is_empty":
        return left is None or left == "" or left == []
    if operator == "is_true":
        return left is True
    if operator == "date_before":
        return datetime.fromisoformat(str(left)).date() < datetime.fromisoformat(str(right)).date()
    raise ValueError(f"Unsupported condition operator: {operator}")
