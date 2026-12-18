"""Демонстраційний режим: підмінні моделі й тестове сховище — без ключа, мережі та справжньої бази знань.

Дані тут — службові (demo), вони НЕ є базою знань лабораторної роботи 2.
"""

import json
import re
import tempfile
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path

import chromadb
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from kb.embedder import HashEmbedder
from kb.facade import KnowledgeBase
from kb.indexer import index_vault
from kb.store import open_collection

from .journal import Journal
from .service import Workbench

DEMO_YAML = """name: CI
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    strategy:
      matrix:
        python: ["3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
          cache: pip
      - run: pip install -r requirements.txt
      - run: pytest
"""

DEMO_NOTES = {
    "Практики/Закріплення версій дій.md": "---\ntags: [actions]\nsource: demo\nupdated: 2026-01-01\n---\n"
    "## Правило\nКожну дію в workflow закріплюють за тегом версії або SHA коміту, а не за гілкою main.\n\n"
    "## Чому\nГілка main може змінитися без попередження. Див. [[Мінімальні права]].\n",
    "Практики/Мінімальні права.md": "---\ntags: [actions, безпека]\nsource: demo\nupdated: 2026-01-01\n---\n"
    "## Правило\nДля GITHUB_TOKEN задають permissions: contents: read і розширюють лише там, де потрібно.\n\n"
    "## Пов'язане\nДив. [[Закріплення версій дій]] і [[Кешування залежностей]].\n",
    "Практики/Кешування залежностей.md": "---\ntags: [actions, вартість]\nsource: demo\nupdated: 2026-01-01\n---\n"
    "## Правило\nКеш pip або npm скорочує час збирання і вартість хвилин виконання.\n\n"
    "## Пов'язане\nДив. [[Мінімальні права]].\n",
}


DEMO_THRESHOLD = 0.9


class RoleModel(BaseLlm):
    """Підмінна модель ADK: відповідь залежить від ролі (рядок 'ROLE: name.' в інструкції)."""

    model: str = "role-model"
    scripts: dict = Field(default_factory=dict)
    seen: list = Field(default_factory=list)  # (роль, текст інструкції)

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


def lead(verdict="approve", yaml_text=DEMO_YAML, feedback=""):
    return {"verdict": verdict, "final_yaml": yaml_text, "feedback": feedback}


def make_demo_model(**overrides) -> RoleModel:
    scripts = {
        "pipeline_writer": [
            {"yaml_text": DEMO_YAML, "summary": "Тести Python на push і pull request."}
        ],
        "security_reviewer": [{"findings": [], "score": 9, "approved": True}],
        "cost_reviewer": [{"findings": [], "score": 8, "estimated_minutes_per_run": 4}],
        "devops_lead": [lead()],
    }
    scripts.update(overrides)
    return RoleModel(scripts=scripts)


class FakeAnswerer:
    """Відповідає першим фрагментом із цитатою — без LLM."""

    def answer(self, question: str, fragments: str) -> tuple[str, int]:
        m = re.search(
            r'source="(\[\[[^\]]+\]\])"[^>]*>\n(.*?)\n</fragment>', fragments, re.DOTALL
        )
        return (f"{m.group(2).strip()} {m.group(1)}", 0) if m else ("", 0)


def build_demo_kb(root: Path) -> KnowledgeBase:
    vault = root / "demo-vault"
    for rel, text in DEMO_NOTES.items():
        f = vault / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    (vault / "Inbox").mkdir(exist_ok=True)
    emb = HashEmbedder(dim=1024)
    col = open_collection(
        chromadb.EphemeralClient(), emb, name=f"demo_{uuid.uuid4().hex}"
    )
    index_vault(vault, col, emb, 900)
    return KnowledgeBase(
        vault, col, emb, threshold=DEMO_THRESHOLD
    )  # лексичний ембедер: поріг вищий, ніж для Gemini


def build_demo_service(model=None) -> Workbench:
    root = Path(tempfile.mkdtemp(prefix="workbench-demo-"))
    return Workbench(
        Journal(str(root / "demo.db")),
        model or make_demo_model(),
        FakeAnswerer(),
        build_demo_kb(root),
        vault_name="demo-vault",
        demo=True,
    )
