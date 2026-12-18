"""Координатор з експертами (mode=single_turn): тести на підмінній моделі, без API."""

import asyncio

from app.agent import DEFAULT_MODEL
from app.agents import Metrics
from app.coordinator import build_coordinator
from app.nodes import analyze_workflow
from app.runner import run_system
from tests.unit.role_model import (
    BAD_YAML,
    COST,
    DRAFT,
    GOOD_YAML,
    SECURITY,
    CoordinatorModel,
    lead,
)

FULL_PLAN = [
    "pipeline_writer",
    "security_reviewer",
    "cost_reviewer",
    "devops_lead",
    None,
]


def run(model):
    metrics = Metrics()
    res = asyncio.run(
        run_system(
            build_coordinator(model, metrics), "Створи CI для Python-проєкту з pytest"
        )
    )
    return res, metrics


def make(plan, final_text=GOOD_YAML, **scripts):
    base = {
        "pipeline_writer": [DRAFT],
        "security_reviewer": [SECURITY],
        "cost_reviewer": [COST],
        "devops_lead": [lead()],
    }
    base.update(scripts)
    return CoordinatorModel(scripts=base, plan=plan, final_text=final_text)


def test_coordinator_calls_experts_in_planned_order():
    res, m = run(make(FULL_PLAN))
    calls = [t["output"] for t in res.trace if str(t["output"]).startswith("call:")]
    assert calls == [
        "call:pipeline_writer",
        "call:security_reviewer",
        "call:cost_reviewer",
        "call:devops_lead",
    ]
    assert m.calls["coordinator"] == 5 and all(
        m.calls[e] == 1
        for e in (
            "pipeline_writer",
            "security_reviewer",
            "cost_reviewer",
            "devops_lead",
        )
    )
    assert analyze_workflow(res.output).valid


def test_coordinator_has_no_gate_against_invalid_yaml():
    """Головна відмінність від графа: координатор повертає те, що вирішила модель, без детермінованої перевірки."""
    res, _ = run(make(FULL_PLAN, final_text=BAD_YAML))
    assert res.output == BAD_YAML and not analyze_workflow(res.output).valid


def test_coordinator_may_skip_experts_unlike_the_graph():
    _res, m = run(
        make(["pipeline_writer", None])
    )  # модель вирішила не викликати рецензентів
    assert m.calls["security_reviewer"] == 0 and m.calls["devops_lead"] == 0


def test_experts_are_single_turn_agents():
    coordinator = build_coordinator(CoordinatorModel(scripts={}, plan=[]))
    assert {a.name: getattr(a, "mode", None) for a in coordinator.sub_agents} == {
        "pipeline_writer": "single_turn",
        "security_reviewer": "single_turn",
        "cost_reviewer": "single_turn",
        "devops_lead": "single_turn",
    }


def test_model_name_comes_from_environment(monkeypatch):
    import importlib

    import app.agent as agent_module

    monkeypatch.setenv("GEMINI_MODEL", "my-test-model")
    assert importlib.reload(agent_module).MODEL == "my-test-model"
    monkeypatch.delenv("GEMINI_MODEL")
    assert importlib.reload(agent_module).MODEL == DEFAULT_MODEL
