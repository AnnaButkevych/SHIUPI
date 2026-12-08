import pytest

from agent.environment import (
    GIT_COMMANDS,
    NOT_FOUND,
    lookup_git_command,
    rewrites_history,
)


def test_existing_command():
    assert lookup_git_command("rebase").startswith("rebase:")


@pytest.mark.parametrize("raw, key", [
    ("  Git Rebase ", "rebase"),
    ("cherry_pick", "cherry-pick"),
    ("CHERRY PICK", "cherry-pick"),
])
def test_name_is_normalized(raw, key):
    assert lookup_git_command(raw).startswith(f"{key}:")


def test_unknown_command():
    assert lookup_git_command("stash").startswith(NOT_FOUND)


def test_environment_has_required_objects():
    assert len(GIT_COMMANDS) >= 5
    assert all(k == k.lower() for k in GIT_COMMANDS)


def test_rewrites_history_values():
    assert "rewrites_history=yes" in rewrites_history("rebase")
    assert "rewrites_history=yes" in rewrites_history("reset")
    assert "rewrites_history=no" in rewrites_history("revert")
    assert "rewrites_history=conditional" in rewrites_history("git commit")


def test_rewrites_history_unknown():
    assert rewrites_history("bisect").startswith(NOT_FOUND)


def test_every_command_has_history_info():
    assert set(GIT_COMMANDS) == {k for k in GIT_COMMANDS if not rewrites_history(k).startswith(NOT_FOUND)}
