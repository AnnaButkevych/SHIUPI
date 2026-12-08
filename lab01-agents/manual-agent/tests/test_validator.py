import pytest

from agent.errors import DecisionError
from agent.validator import validate_decision


def test_valid_lookup():
    validate_decision({"action": "lookup_git_command", "arguments": {"name": "merge"}})


def test_valid_second_action():
    validate_decision({"action": "rewrites_history", "arguments": {"command": "reset"}})


@pytest.mark.parametrize("decision", [
    {"action": "delete_files", "arguments": {}},                      # дії немає у whitelist
    {"action": "lookup_git_command", "arguments": {}},                # бракує аргументу
    {"action": "lookup_git_command", "arguments": {"name": 42}},      # хибний тип
    {"action": "lookup_git_command", "arguments": {"name": "  "}},    # порожній рядок
    {"action": "rewrites_history", "arguments": {"name": "reset"}},   # хибна назва аргументу
    {"action": "finish"},                                             # немає arguments
])
def test_invalid_decisions(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)
