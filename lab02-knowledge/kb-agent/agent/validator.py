"""Guardrail: модель пропонує, програма вирішує."""

from .errors import DecisionError

# Білий список дій: обов'язкові аргументи (action space)
ALLOWED_ACTIONS: dict[str, set[str]] = {
    "search_knowledge": {"query"},
    "read_note": {"note"},
    "write_note": {"title", "content"},   # без аргументу confirmed: підтвердження дає лише людина
    "finish": {"answer"},
}
# Необов'язкові аргументи (теж лише рядки)
OPTIONAL_ARGUMENTS: dict[str, set[str]] = {
    "search_knowledge": {"tag"},
}


def validate_decision(decision: dict) -> None:
    action = decision.get("action")
    if action not in ALLOWED_ACTIONS:
        raise DecisionError(f"unknown action: {action!r}")

    arguments = decision.get("arguments")
    if not isinstance(arguments, dict):
        raise DecisionError("arguments must be a JSON object")

    required = ALLOWED_ACTIONS[action]
    optional = OPTIONAL_ARGUMENTS.get(action, set())
    missing = required - arguments.keys()
    if missing:
        raise DecisionError(f"missing arguments for {action}: {sorted(missing)}")
    extra = arguments.keys() - required - optional
    if extra:
        raise DecisionError(f"unexpected arguments for {action}: {sorted(extra)}")

    for key in required:
        value = arguments[key]
        if not isinstance(value, str) or not value.strip():
            raise DecisionError(f"argument {key!r} must be a non-empty string")
    for key in optional & arguments.keys():
        if not isinstance(arguments[key], str):
            raise DecisionError(f"argument {key!r} must be a string")
