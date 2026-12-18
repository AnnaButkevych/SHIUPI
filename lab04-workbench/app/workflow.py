"""Граф (ЛР 4): перевірка запиту -> контекст з бази знань -> автор -> перевірка формату -> (безпека ‖ вартість) -> Join -> lead -> рішення."""

from google.adk.workflow import DEFAULT_ROUTE, START, JoinNode, Workflow

from .agents import Metrics, build_agents
from .nodes import (
    build_report,
    check_draft,
    decide,
    make_kb_context,
    merge_reviews,
    validate_request,
)

MAX_CONCURRENCY = 2


def build_workflow(
    model, metrics: Metrics | None = None, context_provider=None
) -> Workflow:
    a = build_agents(model, metrics)
    kb_context = make_kb_context(context_provider)
    join = JoinNode(name="reviews_join")
    return Workflow(
        name="ci_team",
        edges=[
            (START, validate_request),
            (
                validate_request,
                {
                    "ok": kb_context,
                    "rejected": build_report,
                    DEFAULT_ROUTE: build_report,
                },
            ),
            (kb_context, a["pipeline_writer"]),
            (a["pipeline_writer"], check_draft),
            # DEFAULT_ROUTE: невідомий маршрут не обриває граф, а веде до звіту зі статусом routing_error
            (
                check_draft,
                {
                    "valid": (a["security_reviewer"], a["cost_reviewer"]),
                    "retry": a["pipeline_writer"],
                    "give_up": build_report,
                    DEFAULT_ROUTE: build_report,
                },
            ),
            (a["security_reviewer"], join),
            (a["cost_reviewer"], join),
            (join, merge_reviews),
            (merge_reviews, a["devops_lead"]),
            (a["devops_lead"], decide),
            (
                decide,
                {
                    "revise": a["pipeline_writer"],
                    "done": build_report,
                    DEFAULT_ROUTE: build_report,
                },
            ),
        ],
        max_concurrency=MAX_CONCURRENCY,
    )
