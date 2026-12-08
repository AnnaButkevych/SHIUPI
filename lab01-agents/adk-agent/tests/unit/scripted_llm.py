"""Підроблена модель для тестів без API."""

from collections.abc import AsyncGenerator

from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


class ScriptedLlm(BaseLlm):
    """Спершу викликає інструмент, після результату відповідає текстом."""

    model: str = "scripted"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1]
        responses = [
            p.function_response for p in last.parts or [] if p.function_response
        ]
        if responses:
            text = f"Відповідь на основі інструмента: {responses[0].response}"
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text=text)])
            )
        else:
            call = types.Part.from_function_call(
                name="lookup_git_command", args={"name": "rebase"}
            )
            yield LlmResponse(content=types.Content(role="model", parts=[call]))
