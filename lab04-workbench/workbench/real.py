"""Збирання справжнього сервісу: Gemini, база знань з ЛР 2, журнал SQLite."""

from google.adk.models import Gemini
from google.genai import types

from kb.facade import open_kb

from .answerer import GeminiAnswerer
from .config import Settings
from .journal import Journal
from .service import Workbench


def build_real_service(s: Settings) -> Workbench:
    from pathlib import Path

    kb = open_kb()
    model = Gemini(model=s.model, retry_options=types.HttpRetryOptions(attempts=3))
    return Workbench(
        Journal(s.db_path),
        model,
        GeminiAnswerer(s.model),
        kb,
        vault_name=Path(s.vault).name,
    )
