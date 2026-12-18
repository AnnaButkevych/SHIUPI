"""Тести графа з підмінною моделлю: жодних звернень до API."""

import asyncio

from app.agents import Metrics
from app.nodes import MAX_FORMAT_RETRIES, MAX_ITERATIONS
from app.runner import run_system
from app.workflow import build_workflow
from tests.unit.role_model import BAD_YAML, DRAFT, lead, make_model

REQUEST = "Створи CI для Python-проєкту з pytest і деплоєм на GitHub Pages"


def run(model, query=REQUEST):
    metrics = Metrics()
    res = asyncio.run(run_system(build_workflow(model, metrics), query))
    return res, metrics


def nodes_of(res):
    return [t["node"] for t in res.trace]


def test_happy_path_four_llm_calls_and_parallel_reviews():
    model = make_model()
    res, m = run(model)
    assert res.output["status"] == "approved" and res.output["iterations"] == 0
    assert "on:" in res.output["workflow_yaml"]
    assert dict(m.calls) == {
        "pipeline_writer": 1,
        "security_reviewer": 1,
        "cost_reviewer": 1,
        "devops_lead": 1,
    }
    # обидва рецензенти відпрацювали до lead; lead отримав обидва висновки
    names = nodes_of(res)
    assert names.index("devops_lead") > max(
        names.index("security_reviewer"), names.index("cost_reviewer")
    )
    lead_prompt = next(t for r, t in model.seen if r == "devops_lead")
    assert "SECURITY: score 9/10" in lead_prompt and "COST: score 8/10" in lead_prompt


def test_revision_loop_returns_feedback_to_writer():
    model = make_model(
        devops_lead=[lead("revise", feedback="Додай кешування pip"), lead()]
    )
    res, m = run(model)
    assert res.output["status"] == "approved" and res.output["iterations"] == 1
    assert m.calls["pipeline_writer"] == 2 and m.calls["devops_lead"] == 2
    second_writer = [t for r, t in model.seen if r == "pipeline_writer"][1]
    assert "Додай кешування pip" in second_writer


def test_loop_stops_at_iteration_limit():
    model = make_model(
        devops_lead=[lead("revise", feedback="ще раз")]
    )  # lead ніколи не погоджує
    res, m = run(model)
    assert res.output["status"] == "max_iterations"
    assert res.output["iterations"] == MAX_ITERATIONS
    assert m.calls["devops_lead"] == MAX_ITERATIONS + 1


def test_invalid_draft_is_returned_to_writer_then_accepted():
    bad = {"yaml_text": BAD_YAML, "summary": "bad"}
    model = make_model(pipeline_writer=[bad, DRAFT])
    res, m = run(model)
    assert res.output["status"] == "approved"
    assert (
        m.calls["pipeline_writer"] == 2 and m.calls["security_reviewer"] == 1
    )  # рецензенти не бачили невалідного
    assert (
        "not pinned" in [t for r, t in model.seen if r == "pipeline_writer"][1]
    )  # автор отримав помилки


def test_writer_that_never_fixes_yaml_gives_up_without_reviewers():
    bad = {"yaml_text": BAD_YAML, "summary": "bad"}
    res, m = run(make_model(pipeline_writer=[bad]))
    assert res.output["status"] == "invalid_draft"
    assert m.calls["pipeline_writer"] == MAX_FORMAT_RETRIES + 1
    assert m.calls["security_reviewer"] == 0 and m.calls["devops_lead"] == 0


def test_bad_request_is_rejected_without_model_calls():
    model = make_model()
    res, m = run(model, query="ok")
    assert res.output["status"] == "rejected"
    assert m.total_calls == 0 and model.seen == []


def test_lead_with_invalid_final_yaml_cannot_be_approved():
    model = make_model(devops_lead=[lead("approve", yaml_text=BAD_YAML), lead()])
    res, _ = run(model)
    assert res.output["status"] == "approved" and res.output["iterations"] == 1
    assert "invalid" in [t for r, t in model.seen if r == "pipeline_writer"][1]


def test_unknown_route_ends_in_routing_error_report(monkeypatch):
    from google.adk.events import Event

    import app.nodes as nodes

    # підміняємо вузол перевірки так, щоб він повернув невідомий маршрут
    @nodes.node(name="validate_request")
    def weird(ctx, node_input):
        ctx.state["iteration"] = 0
        return Event(output="?", route="weird")

    monkeypatch.setattr("app.workflow.validate_request", weird)
    res, metrics = run(make_model())
    assert res.output["status"] == "routing_error" and metrics.total_calls == 0
