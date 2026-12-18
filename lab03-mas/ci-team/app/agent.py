"""Точка входу ADK (Playground, agents-cli): граф як кореневий вузол."""

import os

from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .workflow import build_workflow

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)  # змінюється в .env без правки коду

root_agent = build_workflow(
    Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
)

app = App(root_agent=root_agent, name="app")
