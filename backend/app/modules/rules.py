from datetime import date, datetime
from typing import Any


def resolve(value: Any, context: dict) -> Any:
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        current: Any = context
        for part in value[2:-1].split("."):
            if not isinstance(current, dict) or part not in current:
                return None
            current = current[part]
        return current
    return value

def evaluate_rule(rule: dict, context: dict) -> bool:
    if "and" in rule:
        return all(evaluate_rule(child, context) for child in rule["and"])
    if "or" in rule:
        return any(evaluate_rule(child, context) for child in rule["or"])
    if "not" in rule:
        return not evaluate_rule(rule["not"], context)
    operator = rule.get("operator")
    left = resolve(rule.get("left"), context)
    right = resolve(rule.get("right"), context)
    if operator == "equals":
        return left == right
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
    if operator == "is_empty":
        return left is None or left == ""
    if operator == "date_before":
        left_date = left if isinstance(left, date) else datetime.fromisoformat(str(left)).date()
        right_date = right if isinstance(right, date) else datetime.fromisoformat(str(right)).date()
        return left_date < right_date
    raise ValueError(f"Unsupported rule operator: {operator}")

def invoice_requires_approval(context: dict, threshold: float = 1000.0) -> bool:
    amount = context.get("invoice", {}).get("amount")
    if amount is None:
        return True
    return float(amount) >= threshold
