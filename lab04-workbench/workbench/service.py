"""Сервісний шар: по одному методу на сценарій використання. Не залежить від Streamlit.

UC1 ask_kb          — питання до бази знань з джерелами
UC2 run_team        — запуск команди агентів (контекст із бази знань, хід роботи)
UC3 validate_yaml / export_artifact — перевірка і експорт ci.yml
UC4 save_to_kb      — збереження погодженого людиною результату в Inbox/
UC5 history / rate_run / export_history_csv — журнал і оцінка
"""

import asyncio
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from app.agents import Metrics
from app.nodes import YamlCheck, analyze_workflow
from app.runner import run_system
from app.workflow import build_workflow
from kb.facade import KnowledgeBase, is_not_found, refs_in
from kb.vault import VaultPathError, resolve_in_vault

from .exporter import Artifact, build_kb_note, clean_reviewer, export_workflow, slugify
from .journal import Journal, Stats

NO_ANSWER = "У базі знань немає інформації на це питання."
CITATION = re.compile(r"\[\[([^\]]+)\]\]")


class ConfirmationRequired(PermissionError):
    """Збереження в базу знань потребує явного підтвердження людини."""


class ReviewerRequired(PermissionError):
    """Збереження в базу знань потребує імені людини-рецензента (хто відповідає за запис)."""


@dataclass
class KbAnswer:
    text: str
    sources: list[str] = field(
        default_factory=list
    )  # посилання [[Нотатка#Розділ]] знайдених фрагментів
    found: bool = False
    run_id: int = 0
    invalid_citations: list[str] = field(
        default_factory=list
    )  # цитати відповіді, яких не було серед знайдених фрагментів
    linked_text: str = ""  # відповідь із клікабельними посиланнями на нотатки


@dataclass
class TeamRun:
    run_id: int
    status: str
    yaml_text: str = ""
    reason: str = ""
    security_score: int | None = None
    cost_score: int | None = None
    minutes: int | None = None
    iterations: int = 0
    llm_calls: int = 0
    tokens: int = 0
    seconds: float = 0.0
    kb_refs: list[str] = field(default_factory=list)
    reviewed: bool = False
    trace: list[dict] = field(default_factory=list)

    @property
    def can_export(self) -> bool:
        """Експорт дозволено лише після вердикту devops_lead і за валідного YAML."""
        return (
            self.reviewed
            and bool(self.yaml_text)
            and analyze_workflow(self.yaml_text).valid
        )


class Workbench:
    def __init__(
        self,
        journal: Journal,
        model,
        answerer,
        kb: KnowledgeBase | None = None,
        vault_name: str = "kb-vault",
        demo: bool = False,
    ):
        self.journal, self.model, self.answerer, self.kb = journal, model, answerer, kb
        self.vault_name, self.demo = vault_name, demo

    # ---------- UC1 ----------
    def ask_kb(self, question: str) -> KbAnswer:
        question = question.strip()
        if not question:
            raise ValueError("question is empty")
        if self.kb is None:
            return KbAnswer(
                "База знань не під'єднана.",
                run_id=self.journal.add_run(
                    kind="kb_chat", query=question, status="no_kb", demo=self.demo
                ),
            )
        t0 = time.perf_counter()
        observation = self.kb.search(question)
        if is_not_found(observation):  # без звернення до моделі: нічого не вигадуємо
            rid = self.journal.add_run(
                kind="kb_chat",
                query=question,
                status="not_found",
                seconds=time.perf_counter() - t0,
                demo=self.demo,
            )
            return KbAnswer(NO_ANSWER, found=False, run_id=rid)
        text, tokens = self.answerer.answer(question, observation)
        sources = refs_in(observation)
        # перевірка цитат: посилання у відповіді мають бути серед фрагментів, які справді знайдено
        cited = list(dict.fromkeys(f"[[{m}]]" for m in CITATION.findall(text)))
        invalid = [c for c in cited if c not in sources]
        rid = self.journal.add_run(
            kind="kb_chat",
            query=question,
            status="answered" if not invalid else "invalid_citations",
            llm_calls=1,
            tokens=tokens,
            seconds=time.perf_counter() - t0,
            kb_refs=sources,
            demo=self.demo,
        )
        return KbAnswer(
            text, sources, True, rid, invalid, self._link_citations(text, sources)
        )

    def _link_citations(self, text: str, sources: list[str]) -> str:
        """[[Нотатка#Розділ]] -> клікабельне посилання obsidian://; непідтверджені цитати позначаються ⚠️."""

        def repl(m: re.Match) -> str:
            ref = f"[[{m.group(1)}]]"
            url = self.source_link(ref) if ref in sources else None
            if ref not in sources:
                return f"⚠️ {ref}"
            return f"[{m.group(1)}]({url})" if url else ref

        return CITATION.sub(repl, text)

    def source_link(self, ref: str) -> str | None:
        """obsidian://-посилання на нотатку з посилання [[Нотатка#Розділ]]; None, якщо нотатки немає."""
        if self.kb is None:
            return None
        title = ref.strip("[]").split("#")[0]
        try:
            file = resolve_in_vault(self.kb.vault_root, title)
        except VaultPathError:
            return None
        if not file.exists():
            return None
        rel = (
            file.relative_to(Path(self.kb.vault_root).resolve())
            .with_suffix("")
            .as_posix()
        )
        return f"obsidian://open?vault={quote(self.vault_name)}&file={quote(rel)}"

    # ---------- UC2 ----------
    def _context(self, request: str):
        if self.kb is None:
            return "", []
        obs = self.kb.search(request)
        return ("", []) if is_not_found(obs) else (obs, refs_in(obs))

    def run_team(self, request: str, on_event=None) -> TeamRun:
        metrics = Metrics()
        workflow = build_workflow(self.model, metrics, self._context)
        res = asyncio.run(run_system(workflow, request, on_event=on_event))
        out = res.output if isinstance(res.output, dict) else {}
        run = TeamRun(
            run_id=0,
            status=out.get("status", "error"),
            yaml_text=out.get("workflow_yaml", ""),
            reason=out.get("reason", "") or str(out.get("errors", "")),
            security_score=out.get("security_score"),
            cost_score=out.get("cost_score"),
            minutes=out.get("estimated_minutes_per_run"),
            iterations=out.get("iterations", 0),
            llm_calls=metrics.total_calls,
            tokens=metrics.tokens,
            seconds=res.seconds,
            kb_refs=out.get("kb_refs", []),
            # вердикт devops_lead підтверджує сам трасувальний слід, а не лише прапорець звіту
            reviewed=bool(out.get("reviewed"))
            and any(t["node"] == "devops_lead" for t in res.trace),
            trace=res.trace,
        )
        run.run_id = self.journal.add_run(
            kind="team",
            query=request,
            status=run.status,
            llm_calls=run.llm_calls,
            tokens=run.tokens,
            seconds=run.seconds,
            iterations=run.iterations,
            kb_refs=run.kb_refs,
            yaml_valid=analyze_workflow(run.yaml_text).valid if run.yaml_text else None,
            demo=self.demo,
        )
        return run

    # ---------- UC3 ----------
    def validate_yaml(self, text: str) -> YamlCheck:
        return analyze_workflow(text)

    def export_artifact(self, run: TeamRun, edited_yaml: str | None = None) -> Artifact:
        """Експорт ci.yml. Без вердикту рецензента (reviewed=False) експорт заборонено."""
        if not run.reviewed:
            raise PermissionError(
                "the result was not reviewed by devops_lead; export is not allowed"
            )
        return export_workflow(
            edited_yaml if edited_yaml is not None else run.yaml_text
        )

    # ---------- UC4 ----------
    def save_to_kb(
        self,
        run: TeamRun,
        title: str,
        yaml_text: str,
        confirmed: bool,
        reviewer: str = "",
    ) -> str:
        """Зберігає погоджений результат як нотатку Inbox/<slug>.md. Наявні файли не перезаписує."""
        if not confirmed:
            raise ConfirmationRequired(
                "saving to the knowledge base requires explicit human confirmation"
            )
        reviewer = clean_reviewer(reviewer)
        if len(reviewer) < 2:
            raise ReviewerRequired(
                "saving to the knowledge base requires the name of the human reviewer"
            )
        if self.kb is None:
            raise RuntimeError("the knowledge base is not connected")
        if not run.reviewed:
            raise PermissionError("the result was not reviewed by devops_lead")
        export_workflow(yaml_text)  # YAML має бути валідним
        inbox = Path(self.kb.vault_root).resolve() / "Inbox"
        inbox.mkdir(exist_ok=True)
        slug, n = slugify(title), 1
        while True:
            path = inbox / (f"{slug}.md" if n == 1 else f"{slug}-{n}.md")
            try:
                with path.open(
                    "x", encoding="utf-8"
                ) as f:  # 'x': ніколи не перезаписує
                    f.write(
                        build_kb_note(
                            title,
                            yaml_text,
                            title,
                            run.run_id,
                            time.strftime("%Y-%m-%d"),
                            reviewer,
                        )
                    )
                break
            except FileExistsError:
                n += 1
        rel = path.relative_to(Path(self.kb.vault_root).resolve()).as_posix()
        self.journal.set_saved(run.run_id, rel)
        return rel

    # ---------- UC5 ----------
    def history(self, limit: int = 200) -> list[dict]:
        return self.journal.list_runs(limit)

    def stats(self) -> Stats:
        return self.journal.stats()

    def rate_run(self, run_id: int, rating: int, comment: str = "") -> None:
        self.journal.set_rating(run_id, rating, comment)

    def export_history_csv(self) -> str:
        return self.journal.export_csv()
