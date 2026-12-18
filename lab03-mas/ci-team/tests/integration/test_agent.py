"""Інтеграційний тест зі справжньою моделлю: потребує GEMINI_API_KEY у .env (у CI пропускається)."""

import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.agent import root_agent
from app.runner import run_system

load_dotenv()


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY is not set")
def test_team_returns_report_for_real_model() -> None:
    res = asyncio.run(
        run_system(root_agent, "Python-проєкт: pytest на push, кеш pip, Python 3.12")
    )
    assert isinstance(res.output, dict) and res.output["status"] in {
        "approved",
        "max_iterations",
    }
    assert "jobs" in res.output["workflow_yaml"]
