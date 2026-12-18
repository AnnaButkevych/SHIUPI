"""Детерміновані вузли графа і чиста функція перевірки YAML (без звернень до моделі)."""

import re
from dataclasses import dataclass, field

import yaml
from google.adk.events import Event
from google.adk.workflow import node
from google.genai import types

MAX_ITERATIONS = 2  # скільки разів lead може повернути чернетку авторові
MAX_FORMAT_RETRIES = 2  # скільки разів автору повертають невалідний YAML
MIN_REQUEST, MAX_REQUEST = 15, 3000

SECRET_PATTERNS = [
    r"ghp_[A-Za-z0-9]{20,}",
    r"AIza[0-9A-Za-z_\-]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY",
]
VERSION_REF = re.compile(r"^v?\d+(\.\d+){0,2}([-+][\w.]+)?$")
SHA_REF = re.compile(r"^[0-9a-f]{40}$")


@dataclass
class YamlCheck:
    valid: bool
    errors: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        return "OK" if self.valid else "; ".join(self.errors)


def _pinned(ref: str) -> bool:
    return bool(VERSION_REF.match(ref) or SHA_REF.match(ref))


def _check_uses(uses: str, where: str, errors: list[str]) -> None:
    if uses.startswith("./"):
        return  # локальна дія/workflow репозиторію
    if uses.startswith("docker://"):
        image = uses[len("docker://") :]
        tag = image.rsplit(":", 1)[1] if ":" in image.rsplit("/", 1)[-1] else ""
        if not tag or tag == "latest":
            errors.append(f"{where}: docker image '{uses}' is not pinned to a tag")
        return
    if "@" not in uses:
        errors.append(f"{where}: action '{uses}' has no version (@ref)")
        return
    ref = uses.rsplit("@", 1)[1]
    if not _pinned(ref):
        errors.append(
            f"{where}: action '{uses}' is not pinned to a version tag or commit SHA (ref '{ref}')"
        )


def analyze_workflow(text: str) -> YamlCheck:
    """Перевіряє: YAML розбирається; є ключі on і jobs; кожну дію зафіксовано за версією.

    Увага: у YAML 1.1 (PyYAML) ключ `on` розбирається як булеве True, тому перевіряємо обидва варіанти.
    """
    errors: list[str] = []
    actions: list[str] = []
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return YamlCheck(False, [f"YAML does not parse: {str(exc).splitlines()[0]}"])
    if not isinstance(data, dict):
        return YamlCheck(False, ["top level of the workflow must be a mapping"])
    if "on" not in data and True not in data:
        errors.append("missing top-level key 'on'")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        errors.append("missing or empty top-level key 'jobs'")
        return YamlCheck(False, errors)
    for name, job in jobs.items():
        if not isinstance(job, dict):
            errors.append(f"job '{name}' must be a mapping")
            continue
        if "uses" in job:  # виклик reusable workflow
            actions.append(job["uses"])
            _check_uses(str(job["uses"]), f"job '{name}'", errors)
            continue
        if "runs-on" not in job:
            errors.append(f"job '{name}': missing 'runs-on'")
        steps = job.get("steps")
        if not isinstance(steps, list) or not steps:
            errors.append(f"job '{name}': missing or empty 'steps'")
            continue
        for i, step in enumerate(steps, start=1):
            if isinstance(step, dict) and "uses" in step:
                actions.append(str(step["uses"]))
                _check_uses(str(step["uses"]), f"job '{name}' step {i}", errors)
    return YamlCheck(not errors, errors, actions)


def request_text(node_input) -> str:
    """Текст запиту з вхідного повідомлення користувача (Content) або рядка."""
    if isinstance(node_input, types.Content):
        return "".join(p.text or "" for p in node_input.parts or []).strip()
    return str(node_input or "").strip()


def validate_request_text(text: str) -> str | None:
    """Повертає причину відхилення або None."""
    if len(text) < MIN_REQUEST:
        return f"request is too short (< {MIN_REQUEST} characters)"
    if len(text) > MAX_REQUEST:
        return f"request is too long (> {MAX_REQUEST} characters)"
    if any(re.search(p, text) for p in SECRET_PATTERNS):
        return "request contains something that looks like a secret or key; remove it"
    return None


@node
def validate_request(ctx, node_input):
    """Вузол 1: перевірка вхідного запиту без звернень до моделі."""
    text = request_text(node_input)
    reason = validate_request_text(text)
    ctx.state["iteration"] = 0
    ctx.state["format_retries"] = 0
    ctx.state["request"] = text
    if reason:
        ctx.state["status"] = "rejected"
        ctx.state["reason"] = reason
        return Event(output={"rejected": reason}, route="rejected")
    return Event(output={"ok": True}, route="ok")


def make_kb_context(provider):
    """Вузол контексту: бере з бази знань фрагменти за запитом і кладе їх у стан для автора.

    provider(request) -> (текст контексту, список посилань); None — база знань не під'єднана.
    """

    @node(name="kb_context")
    def kb_context(ctx):
        request = ctx.state.get("request", "")
        text, refs = provider(request) if provider else ("", [])
        ctx.state["kb_context"] = text or "(no relevant notes found)"
        ctx.state["kb_refs"] = refs
        return {"refs": refs}

    return kb_context


@node
def check_draft(ctx):
    """Вузол 2: перевірка формату результату агента-автора; невалідне повертається авторові."""
    draft = ctx.state["draft"]
    result = analyze_workflow(draft["yaml_text"])
    ctx.state["draft_yaml"] = draft["yaml_text"]
    if result.valid:
        ctx.state["format_errors"] = ""
        return Event(output={"valid": True, "actions": result.actions}, route="valid")
    retries = ctx.state.get("format_retries", 0)
    ctx.state["format_errors"] = "; ".join(result.errors)
    if retries < MAX_FORMAT_RETRIES:
        ctx.state["format_retries"] = retries + 1
        return Event(output={"valid": False, "errors": result.errors}, route="retry")
    ctx.state["status"] = "invalid_draft"
    return Event(output={"valid": False, "errors": result.errors}, route="give_up")


@node
def merge_reviews(ctx):
    """Вузол 3: збирає висновки рецензентів у текст для devops_lead."""

    def fmt(title: str, review: dict) -> str:
        lines = [f"{title}: score {review['score']}/10"]
        lines += [
            f"- [{f['severity']}] {f['issue']} -> {f['fix']}"
            for f in review["findings"]
        ] or ["- no findings"]
        return "\n".join(lines)

    ctx.state["security_text"] = fmt("SECURITY", ctx.state["security_review"])
    ctx.state["cost_text"] = (
        fmt("COST", ctx.state["cost_review"])
        + f"\nEstimated minutes per run: {ctx.state['cost_review']['estimated_minutes_per_run']}"
    )
    return {"merged": True}


@node
def decide(ctx):
    """Вузол 4: рішення з лічильником ітерацій — завершити чи повернути авторові."""
    lead = ctx.state["lead_decision"]
    final = analyze_workflow(lead["final_yaml"])
    iteration = ctx.state.get("iteration", 0)
    if lead["verdict"] == "approve" and final.valid:
        ctx.state["status"] = "approved"
        ctx.state["final_yaml"] = lead["final_yaml"]
        return Event(output="approved", route="done")
    if iteration < MAX_ITERATIONS:
        ctx.state["iteration"] = iteration + 1
        parts = [lead["feedback"]] if lead["verdict"] == "revise" else []
        if not final.valid:
            parts.append("The lead's final_yaml is invalid: " + "; ".join(final.errors))
        ctx.state["lead_feedback"] = " ".join(p for p in parts if p)
        return Event(output="revise", route="revise")
    ctx.state["status"] = "max_iterations"
    ctx.state["final_yaml"] = (
        lead["final_yaml"] if final.valid else ctx.state["draft_yaml"]
    )
    return Event(output="max_iterations", route="done")


@node
def build_report(ctx):
    """Вузол 5: детермінований підсумковий результат зі стану сесії."""
    status = ctx.state.get("status", "routing_error")
    report = {"status": status, "iterations": ctx.state.get("iteration", 0)}
    if status == "rejected":
        report["reason"] = ctx.state.get("reason", "")
    elif status in ("approved", "max_iterations"):
        report["workflow_yaml"] = ctx.state["final_yaml"]
        report["security_score"] = ctx.state["security_review"]["score"]
        report["cost_score"] = ctx.state["cost_review"]["score"]
        report["estimated_minutes_per_run"] = ctx.state["cost_review"][
            "estimated_minutes_per_run"
        ]
        report["actions"] = analyze_workflow(ctx.state["final_yaml"]).actions
        report["kb_refs"] = ctx.state.get("kb_refs", [])
        report["reviewed"] = (
            True  # status approved/max_iterations можливий лише після devops_lead
        )
    elif status == "invalid_draft":
        report["errors"] = ctx.state.get("format_errors", "")
    else:
        report["reason"] = "the graph received an unknown route"
    ctx.state["report"] = report
    return report
