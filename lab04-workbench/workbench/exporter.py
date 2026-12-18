"""Експорт артефакту етапу «Розгортання»: .github/workflows/ci.yml і note для бази знань."""

import io
import re
import zipfile
from dataclasses import dataclass

from app.nodes import analyze_workflow

WORKFLOW_PATH = ".github/workflows/ci.yml"


class ExportError(ValueError):
    """Артефакт не можна експортувати (YAML не проходить перевірку)."""


@dataclass
class Artifact:
    filename: str
    path: str
    data: bytes
    zip_data: bytes  # архів зі збереженою структурою .github/workflows/ci.yml


def export_workflow(yaml_text: str) -> Artifact:
    check = analyze_workflow(yaml_text)
    if not check.valid:
        raise ExportError("; ".join(check.errors))
    data = yaml_text.rstrip("\n").encode("utf-8") + b"\n"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(WORKFLOW_PATH, data)
    return Artifact("ci.yml", WORKFLOW_PATH, data, buf.getvalue())


def slugify(title: str) -> str:
    slug = re.sub(r"[^\w\-]+", "-", title.strip().lower(), flags=re.UNICODE).strip("-_")
    return slug[:60] or "workflow"


def clean_reviewer(name: str) -> str:
    """Ім'я рецензента в один рядок без символів, що можуть зламати властивості (frontmatter)."""
    only_safe = re.sub(r"[^\w .'’\-]", "", name, flags=re.UNICODE)
    no_rules = re.sub(r"-{3,}", "-", only_safe)  # не плутати з роздільником frontmatter
    return re.sub(r"\s+", " ", no_rules).strip()


def build_kb_note(
    title: str, yaml_text: str, summary: str, run_id: int, date: str, reviewer: str = ""
) -> str:
    """Нотатка для Inbox/: властивості, два розділи другого рівня, YAML у блоці коду."""
    return (
        f"---\ntags: [workflow, workbench]\nsource: workbench run #{run_id}\nreviewed_by: {reviewer}\nupdated: {date}\n---\n"
        f"## Опис\n{summary.strip() or title}\n\n## Workflow\n```yaml\n{yaml_text.rstrip()}\n```\n"
    )
