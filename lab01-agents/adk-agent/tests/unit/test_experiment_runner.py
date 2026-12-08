"""Перевірка підрахунку метрик експерименту на підробній моделі (без API)."""

import asyncio

from google.adk.agents import Agent

from app.agent import INSTRUCTION
from app.environment import lookup_git_command, rewrites_history
from run_experiment import run_query
from tests.unit.scripted_llm import ScriptedLlm


def test_run_query_counts_llm_calls_and_actions() -> None:
    agent = Agent(
        name="adk_agent",
        model=ScriptedLlm(),
        instruction=INSTRUCTION,
        tools=[lookup_git_command, rewrites_history],
    )
    result = asyncio.run(run_query(agent, "Що таке rebase?"))
    assert result["llm_calls"] == 2  # виклик інструмента + фінальний текст
    assert result["actions"] == 1
    assert result["trajectory"] == "lookup_git_command(rebase) -> answer"
    assert "rebase:" in result["answer"]
