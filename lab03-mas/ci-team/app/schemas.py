"""Контракти даних між агентами: схеми Pydantic з описами полів і числовими межами."""

from typing import Literal

from pydantic import BaseModel, Field


class WorkflowDraft(BaseModel):
    yaml_text: str = Field(
        description="Full content of the GitHub Actions file .github/workflows/ci.yml"
    )
    summary: str = Field(
        max_length=600, description="1-3 sentences: what the pipeline does"
    )


class Finding(BaseModel):
    severity: Literal["low", "medium", "high"] = Field(
        description="Severity of the problem"
    )
    issue: str = Field(
        max_length=300, description="What is wrong, mention the job or step"
    )
    fix: str = Field(max_length=300, description="Concrete change that fixes it")


class SecurityReview(BaseModel):
    findings: list[Finding] = Field(
        max_length=8, description="Security problems, most severe first"
    )
    score: int = Field(ge=0, le=10, description="Security score: 0 unsafe, 10 hardened")
    approved: bool = Field(description="True if no high-severity finding remains")


class CostReview(BaseModel):
    findings: list[Finding] = Field(
        max_length=8, description="Cost and runtime problems, most expensive first"
    )
    score: int = Field(
        ge=0, le=10, description="Cost-efficiency score: 0 wasteful, 10 lean"
    )
    estimated_minutes_per_run: int = Field(
        ge=0, le=600, description="Estimated billable minutes of one run"
    )


class LeadDecision(BaseModel):
    verdict: Literal["approve", "revise"] = Field(
        description="approve if the workflow can be used as final_yaml"
    )
    final_yaml: str = Field(
        description="Final workflow file content with accepted review fixes applied"
    )
    feedback: str = Field(
        max_length=800,
        description="If verdict is revise: what the author must change; else empty",
    )
