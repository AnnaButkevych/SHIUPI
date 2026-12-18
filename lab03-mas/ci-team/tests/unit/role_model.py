"""Підмінна модель для тестів: відповідь залежить від ролі (рядок 'ROLE: name.' в інструкції)."""

import json
from collections.abc import AsyncGenerator

from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

GOOD_YAML = """name: CI
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
      - run: pytest
"""
BAD_YAML = "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@main\n"

DRAFT = {"yaml_text": GOOD_YAML, "summary": "Runs tests on push."}
SECURITY = {"findings": [], "score": 9, "approved": True}
COST = {"findings": [], "score": 8, "estimated_minutes_per_run": 4}


def lead(verdict="approve", yaml_text=GOOD_YAML, feedback=""):
    return {"verdict": verdict, "final_yaml": yaml_text, "feedback": feedback}


class RoleModel(BaseLlm):
    """scripts: роль -> список відповідей (dict); остання відповідь повторюється."""

    model: str = "role-model"
    scripts: dict = Field(default_factory=dict)
    seen: list = Field(
        default_factory=list
    )  # (роль, текст інструкції): що бачить кожен агент

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction)
        role = instruction.split("ROLE:")[1].split()[0].strip(".")
        n = sum(1 for r, _ in self.seen if r == role)
        self.seen.append((role, instruction))
        script = self.scripts[role]
        payload = script[min(n, len(script) - 1)]
        yield LlmResponse(
            content=types.Content(
                role="model", parts=[types.Part(text=json.dumps(payload))]
            )
        )


def make_model(**overrides) -> RoleModel:
    scripts = {
        "pipeline_writer": [DRAFT],
        "security_reviewer": [SECURITY],
        "cost_reviewer": [COST],
        "devops_lead": [lead()],
        "single_agent": [DRAFT],
    }
    scripts.update(overrides)
    return RoleModel(scripts=scripts, seen=[])


class CoordinatorModel(RoleModel):
    """Координатор викликає експертів за планом (список імен або None — фінальна відповідь), експерти — як RoleModel."""

    plan: list = Field(default_factory=list)
    final_text: str = GOOD_YAML

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction)
        if "ROLE: coordinator" not in instruction:
            async for r in super().generate_content_async(llm_request, stream):
                yield r
            return
        n = sum(1 for r, _ in self.seen if r == "coordinator")
        self.seen.append(("coordinator", instruction))
        step = self.plan[n] if n < len(self.plan) else None
        if step is None:
            part = types.Part(text=self.final_text)
        else:
            part = types.Part.from_function_call(
                name=step, args={"request": f"task for {step}"}
            )
        yield LlmResponse(content=types.Content(role="model", parts=[part]))
