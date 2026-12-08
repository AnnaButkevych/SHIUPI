"""Модульні тести ADK-агента без звернень до API (підроблена модель)."""

import asyncio

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import INSTRUCTION, root_agent
from app.environment import NOT_FOUND, lookup_git_command, rewrites_history
from tests.unit.scripted_llm import ScriptedLlm


def test_lookup_existing_and_missing() -> None:
    assert lookup_git_command("Cherry Pick").startswith("cherry-pick:")
    assert lookup_git_command("stash").startswith(NOT_FOUND)


def test_rewrites_history_tool() -> None:
    assert "rewrites_history=yes" in rewrites_history("rebase")
    assert "rewrites_history=no" in rewrites_history("merge")


def test_instruction_has_required_sections() -> None:
    for section in (
        "ROLE:",
        "PURPOSE:",
        "LANGUAGE:",
        "BEHAVIOR RULES:",
        "LIMITATIONS:",
    ):
        assert section in INSTRUCTION
    rules = [ln for ln in INSTRUCTION.splitlines() if ln[:2].strip(".").isdigit()]
    assert len(rules) >= 5


def test_agent_registers_custom_tools() -> None:
    names = {getattr(t, "__name__", str(t)) for t in root_agent.tools}
    assert names == {"lookup_git_command", "rewrites_history"}


def test_model_has_bounded_requests_and_retries() -> None:
    model = root_agent.model
    assert isinstance(model, Gemini)
    assert model.client_kwargs["http_options"].timeout == 120_000
    assert model.retry_options is not None
    assert model.retry_options.attempts == 2


def test_adk_calls_tool_end_to_end_without_api() -> None:
    agent = Agent(
        name="adk_agent",
        model=ScriptedLlm(),
        instruction=INSTRUCTION,
        tools=[lookup_git_command, rewrites_history],
    )
    runner = InMemoryRunner(agent=agent, app_name="app")

    async def run() -> list:
        session = await runner.session_service.create_session(
            app_name="app", user_id="u"
        )
        msg = types.Content(role="user", parts=[types.Part(text="Що таке rebase?")])
        return [
            e
            async for e in runner.run_async(
                user_id="u", session_id=session.id, new_message=msg
            )
        ]

    events = asyncio.run(run())
    calls = [fc for e in events for fc in e.get_function_calls()]
    responses = [fr for e in events for fr in e.get_function_responses()]
    assert [c.name for c in calls] == ["lookup_git_command"]
    assert calls[0].args == {"name": "rebase"}
    assert "rebase:" in str(responses[0].response)
