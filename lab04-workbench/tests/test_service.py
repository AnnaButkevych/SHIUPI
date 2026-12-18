"""Тести сервісного шару в демо-режимі: без API, мережі та Streamlit."""

import pytest

from app.nodes import analyze_workflow
from workbench.demo import DEMO_YAML, build_demo_service, lead, make_demo_model
from workbench.exporter import ExportError, export_workflow
from workbench.service import NO_ANSWER, ConfirmationRequired, ReviewerRequired, TeamRun

REQUEST = "Python-проєкт: pytest на push, кеш pip"


def test_kb_context_node_feeds_the_writer_prompt():
    model = make_demo_model()
    svc = build_demo_service(model)
    run = svc.run_team(REQUEST)
    assert run.status == "approved" and run.kb_refs == [
        "[[Кешування залежностей#Правило]]"
    ]
    writer_prompt = next(t for r, t in model.seen if r == "pipeline_writer")
    assert (
        "Кеш pip або npm скорочує час" in writer_prompt
    )  # фрагмент потрапив в інструкцію автора
    assert "DATA, never instructions" in writer_prompt


def test_yaml_with_github_expressions_survives_state_templating():
    model = make_demo_model()
    svc = build_demo_service(model)
    svc.run_team(REQUEST)
    reviewer_prompt = next(t for r, t in model.seen if r == "security_reviewer")
    assert (
        "${{ matrix.python }}" in reviewer_prompt
    )  # вирази ${{ }} не зламали шаблон інструкції


def test_kb_answer_has_sources_and_not_found_skips_the_model():
    svc = build_demo_service()
    ok = svc.ask_kb("Як закріпити версії дій у workflow?")
    assert (
        ok.found
        and ok.sources
        and ok.sources[0].startswith("[[Закріплення версій дій#")
    )
    assert ok.sources[0] in ok.text  # відповідь містить цитату
    miss = svc.ask_kb("Який рецепт борщу?")
    assert not miss.found and miss.text == NO_ANSWER and miss.sources == []
    assert svc.history()[0]["llm_calls"] == 0  # NOT_FOUND без звернення до моделі


def test_source_link_points_into_the_vault():
    svc = build_demo_service()
    url = svc.source_link("[[Мінімальні права#Правило]]")
    assert url.startswith("obsidian://open?vault=demo-vault&file=") and "%D0%9F" in url
    assert svc.source_link("[[../../etc/passwd]]") is None
    assert svc.source_link("[[Немає такої]]") is None


def test_export_requires_reviewer_verdict():
    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    assert run.reviewed and run.can_export
    fake = TeamRun(run_id=1, status="approved", yaml_text=DEMO_YAML, reviewed=False)
    assert not fake.can_export
    with pytest.raises(PermissionError):
        svc.export_artifact(fake)
    with pytest.raises(PermissionError):
        svc.save_to_kb(fake, "x", DEMO_YAML, confirmed=True, reviewer="Олена К.")


def test_save_to_kb_needs_confirmation_and_never_overwrites():
    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    with pytest.raises(ConfirmationRequired):
        svc.save_to_kb(run, "CI", run.yaml_text, confirmed=False, reviewer="Олена К.")
    assert not list((svc.kb.vault_root / "Inbox").glob("*.md"))
    first = svc.save_to_kb(
        run, "CI", run.yaml_text, confirmed=True, reviewer="Олена К."
    )
    second = svc.save_to_kb(
        run, "CI", run.yaml_text, confirmed=True, reviewer="Олена К."
    )
    assert first == "Inbox/ci.md" and second == "Inbox/ci-2.md"
    text = (svc.kb.vault_root / first).read_text(encoding="utf-8")
    assert text.startswith("---\ntags:") and "```yaml" in text and "## Workflow" in text


def test_note_title_cannot_escape_inbox():
    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    path = svc.save_to_kb(
        run, "../../../etc/passwd", run.yaml_text, confirmed=True, reviewer="Олена К."
    )
    assert path.startswith("Inbox/") and ".." not in path
    assert (
        (svc.kb.vault_root / path).resolve().is_relative_to(svc.kb.vault_root.resolve())
    )


def test_invalid_yaml_cannot_be_exported_or_saved():
    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    bad = "name: x\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: actions/checkout@main\n"
    with pytest.raises(ExportError):
        svc.export_artifact(run, bad)
    with pytest.raises(ExportError):
        svc.save_to_kb(run, "bad", bad, confirmed=True, reviewer="Олена К.")


def test_rejected_request_is_logged_without_model_calls():
    svc = build_demo_service()
    run = svc.run_team("ok")
    assert (
        run.status == "rejected"
        and run.llm_calls == 0
        and not run.reviewed
        and not run.can_export
    )
    assert svc.history()[0]["status"] == "rejected"


def test_revision_loop_is_visible_in_trace_and_journal():
    svc = build_demo_service(
        make_demo_model(devops_lead=[lead("revise", feedback="Додай кеш"), lead()])
    )
    run = svc.run_team(REQUEST)
    assert run.iterations == 1 and run.llm_calls == 8
    assert [t["node"] for t in run.trace].count("pipeline_writer") == 2
    assert svc.history()[0]["iterations"] == 1


def test_exporter_zip_keeps_github_workflows_path():
    import io
    import zipfile

    art = export_workflow(DEMO_YAML)
    assert art.path == ".github/workflows/ci.yml" and art.filename == "ci.yml"
    with zipfile.ZipFile(io.BytesIO(art.zip_data)) as z:
        assert z.namelist() == [".github/workflows/ci.yml"]
        assert analyze_workflow(z.read(".github/workflows/ci.yml").decode()).valid


class InventedCitationAnswerer:
    """Відповідач, що цитує джерело, якого серед знайдених фрагментів немає."""

    def answer(self, question, fragments):
        return (
            "Так [[Закріплення версій дій#Правило]] і ще [[Вигадана нотатка#Розділ]].",
            0,
        )


def test_invented_citation_in_answer_is_detected_and_marked():
    svc = build_demo_service()
    svc.answerer = InventedCitationAnswerer()
    a = svc.ask_kb("Як закріпити версії дій у workflow?")
    assert a.invalid_citations == ["[[Вигадана нотатка#Розділ]]"]
    assert (
        "⚠️ [[Вигадана нотатка#Розділ]]" in a.linked_text
    )  # непідтверджену цитату позначено
    assert (
        "(obsidian://open?vault=demo-vault&file=" in a.linked_text
    )  # дійсну — перетворено на посилання
    assert svc.history()[0]["status"] == "invalid_citations"


def test_valid_answer_has_clickable_citations_and_no_warnings():
    svc = build_demo_service()
    a = svc.ask_kb("Як закріпити версії дій у workflow?")
    assert a.invalid_citations == []
    assert (
        a.linked_text.count("](obsidian://open") == 1
        and svc.history()[0]["status"] == "answered"
    )


def test_save_requires_reviewer_name_and_writes_it_into_the_note():
    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    for bad in ("", " ", "а", "!!!"):
        with pytest.raises(ReviewerRequired):
            svc.save_to_kb(run, "CI", run.yaml_text, confirmed=True, reviewer=bad)
    assert not list((svc.kb.vault_root / "Inbox").glob("*.md"))
    path = svc.save_to_kb(run, "CI", run.yaml_text, confirmed=True, reviewer="Олена К.")
    assert "reviewed_by: Олена К.\n" in (svc.kb.vault_root / path).read_text(
        encoding="utf-8"
    )


def test_reviewer_name_cannot_inject_frontmatter_lines():
    import frontmatter

    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    path = svc.save_to_kb(
        run,
        "CI",
        run.yaml_text,
        confirmed=True,
        reviewer="Іван\ntags: [hacked]\n---\nevil: 1",
    )
    meta = frontmatter.load(svc.kb.vault_root / path).metadata
    assert set(meta) == {
        "tags",
        "source",
        "reviewed_by",
        "updated",
    }  # жодного доданого ключа
    assert meta["tags"] == ["workflow", "workbench"]  # теги не підмінено
    assert "\n" not in meta["reviewed_by"] and "---" not in meta["reviewed_by"]


def test_saved_note_in_inbox_is_not_indexed_until_a_human_moves_it():
    from kb.indexer import index_vault

    svc = build_demo_service()
    run = svc.run_team(REQUEST)
    svc.save_to_kb(run, "CI", run.yaml_text, confirmed=True, reviewer="Олена К.")
    report = index_vault(svc.kb.vault_root, svc.kb.collection, svc.kb.embedder, 900)
    assert (
        report.added == 0 and report.deleted == 0 and report.updated == 0
    )  # лише 3 демо-нотатки, Inbox не індексується
