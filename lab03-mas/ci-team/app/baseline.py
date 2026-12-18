"""Базова лінія: один агент, та сама вихідна схема WorkflowDraft, один виклик моделі."""

from google.adk.agents import Agent

from .agents import Metrics
from .schemas import WorkflowDraft

SINGLE = """ROLE: single_agent.
Write a GitHub Actions workflow file (.github/workflows/ci.yml) for the project described below.
Every `uses:` action must be pinned to a version tag (never @main/@master/@latest). Consider
security (least-privilege permissions, no script injection) and cost (caching, timeouts, concurrency).
Output only the schema fields, no markdown fences inside yaml_text.

PROJECT REQUEST:
{request?}
"""


def build_baseline(model, metrics: Metrics | None = None) -> Agent:
    metrics = metrics if metrics is not None else Metrics()

    def before(ctx, request):
        metrics.calls["single_agent"] += 1
        return None

    def after(ctx, response):
        usage = getattr(response, "usage_metadata", None)
        metrics.tokens += int(getattr(usage, "total_token_count", 0) or 0)
        return None

    return Agent(
        name="single_agent",
        model=model,
        instruction=SINGLE,
        output_schema=WorkflowDraft,
        output_key="draft",
        before_model_callback=before,
        after_model_callback=after,
    )
