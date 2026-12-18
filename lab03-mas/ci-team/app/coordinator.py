"""Та сама задача як «координатор з експертами» (просунутий крок 12): sub_agents, mode="single_turn".

Різниця з графом: порядок кроків обирає МОДЕЛЬ-координатор, а не код. Немає детермінованих воріт
(перевірки YAML, лічильників ітерацій), тому правильність результату залежить від самої моделі.
Експерти отримують вхідні дані з аргументу виклику, а не зі стану сесії, тож їхні інструкції без шаблонів {key}.
"""

from google.adk.agents import Agent

from .agents import Metrics
from .schemas import CostReview, LeadDecision, SecurityReview, WorkflowDraft

EXPERT_WRITER = """ROLE: pipeline_writer.
Write a GitHub Actions workflow file (.github/workflows/ci.yml) for the project described in the task.
Rules: top-level keys name, on, permissions, jobs; every `uses:` action pinned to a version tag such as
actions/checkout@v4 or a commit SHA (never @main, @master or @latest); least-privilege `permissions`;
`timeout-minutes` on every job; dependency caching; `concurrency` to cancel superseded runs.
The task may contain feedback to apply. Output only the schema fields."""

EXPERT_SECURITY = """ROLE: security_reviewer.
The task contains a GitHub Actions workflow. Review it ONLY for security: permissions scope, secrets,
unpinned or third-party actions, pull_request_target misuse, script injection via ${{ github.event.* }}.
At most 8 findings, most severe first. approved=true only if no high-severity finding remains."""

EXPERT_COST = """ROLE: cost_reviewer.
The task contains a GitHub Actions workflow. Review it ONLY for cost and run time: runner OS multipliers,
matrix size, caching, timeout-minutes, concurrency cancellation, path filters, redundant jobs.
At most 8 findings; estimate billable minutes of one run as an integer."""

EXPERT_LEAD = """ROLE: devops_lead.
The task contains a project request, a workflow draft, a security review and a cost review. Apply the fixes
you accept and produce final_yaml (complete, valid, every action pinned to a version). verdict=approve if it
is ready to use, otherwise verdict=revise with concrete feedback (at most 800 characters)."""

COORDINATOR = """ROLE: coordinator.
You coordinate four experts, available as tools: pipeline_writer, security_reviewer, cost_reviewer, devops_lead.
Procedure: (1) call pipeline_writer with the project request; (2) pass its workflow to security_reviewer and to
cost_reviewer; (3) call devops_lead with the request, the draft and both reviews; (4) if devops_lead returns
verdict revise, you may call pipeline_writer once more with its feedback and repeat the review;
(5) reply with ONLY the final workflow YAML (devops_lead's final_yaml), no explanations and no markdown fences.
Pass complete texts between experts; do not summarize the workflow."""


def build_coordinator(model, metrics: Metrics | None = None) -> Agent:
    metrics = metrics if metrics is not None else Metrics()

    def expert(name: str, instruction: str, schema, description: str) -> Agent:
        def before(ctx, request):
            metrics.calls[name] += 1
            return None

        def after(ctx, response):
            usage = getattr(response, "usage_metadata", None)
            metrics.tokens += int(getattr(usage, "total_token_count", 0) or 0)
            return None

        return Agent(
            name=name,
            model=model,
            mode="single_turn",
            description=description,
            instruction=instruction,
            output_schema=schema,
            before_model_callback=before,
            after_model_callback=after,
        )

    experts = [
        expert(
            "pipeline_writer",
            EXPERT_WRITER,
            WorkflowDraft,
            "Writes a GitHub Actions workflow YAML for a project description.",
        ),
        expert(
            "security_reviewer",
            EXPERT_SECURITY,
            SecurityReview,
            "Reviews a workflow for security problems.",
        ),
        expert(
            "cost_reviewer",
            EXPERT_COST,
            CostReview,
            "Reviews a workflow for cost and run time.",
        ),
        expert(
            "devops_lead",
            EXPERT_LEAD,
            LeadDecision,
            "Merges reviews and produces the final workflow.",
        ),
    ]

    def before_c(ctx, request):
        metrics.calls["coordinator"] += 1
        return None

    def after_c(ctx, response):
        usage = getattr(response, "usage_metadata", None)
        metrics.tokens += int(getattr(usage, "total_token_count", 0) or 0)
        return None

    return Agent(
        name="coordinator",
        model=model,
        instruction=COORDINATOR,
        sub_agents=experts,
        before_model_callback=before_c,
        after_model_callback=after_c,
    )
