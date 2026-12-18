"""Модульні тести детермінованих функцій (без графа і без моделі)."""

import pytest

from app.nodes import analyze_workflow, validate_request_text
from tests.unit.role_model import BAD_YAML, GOOD_YAML


def test_good_yaml_passes_and_lists_actions():
    r = analyze_workflow(GOOD_YAML)
    assert r.valid and r.actions == ["actions/checkout@v4", "actions/setup-python@v5"]


def test_on_key_parsed_as_boolean_true_is_accepted():
    # PyYAML (YAML 1.1) читає ключ `on` як True — перевірка має це враховувати
    import yaml

    assert True in yaml.safe_load(GOOD_YAML)
    assert analyze_workflow(GOOD_YAML).valid


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("jobs: [unclosed", "does not parse"),
        ("- just\n- a list\n", "must be a mapping"),
        (
            "jobs:\n  a:\n    runs-on: x\n    steps:\n      - run: echo\n",
            "missing top-level key 'on'",
        ),
        ("on: push\n", "missing or empty top-level key 'jobs'"),
        (BAD_YAML, "not pinned"),
        (
            "on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: actions/checkout\n",
            "has no version",
        ),
        (
            "on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: actions/checkout@latest\n",
            "not pinned",
        ),
        ("on: push\njobs:\n  a:\n    steps:\n      - run: echo\n", "missing 'runs-on'"),
        (
            "on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: docker://alpine:latest\n",
            "docker image",
        ),
    ],
)
def test_invalid_workflows(text, fragment):
    r = analyze_workflow(text)
    assert not r.valid and any(fragment in e for e in r.errors), r.errors


def test_sha_and_local_actions_are_pinned():
    sha = "a" * 40
    y = f"on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: actions/checkout@{sha}\n      - uses: ./local-action\n"
    assert analyze_workflow(y).valid


@pytest.mark.parametrize(
    "text, ok",
    [
        ("Створи CI для Python-проєкту з pytest", True),
        ("коротко", False),
        ("x" * 3001, False),
        ("Створи CI, мій токен ghp_" + "a" * 30, False),
        ("Створи CI, ключ AIza" + "b" * 30, False),
    ],
)
def test_request_validation(text, ok):
    assert (validate_request_text(text) is None) == ok
