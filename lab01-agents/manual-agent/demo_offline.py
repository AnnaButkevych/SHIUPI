"""Офлайн-демонстрація циклу: рішення «моделі» підміняє сценарій (без API).

УВАГА: це НЕ запуск реальної моделі. Трасування зберігаються з source=scripted
і слугують лише ілюстрацією роботи валідатора, диспетчера та умов зупинки.
Реальні трасування отримують командою: uv run python main.py "<запит>".
"""

from agent.loop import run_agent
from main import save_trace


def scripted(decisions):
    queue = iter(decisions)
    return lambda goal, obs, step, max_steps: next(queue)


def demo_multistep():
    print("=== DEMO 1: два кроки lookup + finish (запит типу C скорочено) ===")
    d = scripted([
        {"action": "lookup_git_command", "arguments": {"name": "reset"},
         "decision_summary": "Need verified data about reset."},
        {"action": "rewrites_history", "arguments": {"command": "reset"},
         "decision_summary": "Need to know whether reset rewrites history."},
        {"action": "finish", "arguments": {"answer": "reset переміщує гілку на "
         "вказаний коміт і переписує історію (rewrites_history=yes)."},
         "decision_summary": "Both observations are enough."},
    ])
    s = run_agent("Що робить reset і чи переписує він історію?", decide=d)
    save_trace(s, prefix="demo_multistep", source="scripted")


def demo_rejected_action():
    print("\n=== DEMO 2: відмова — вигадана дія відхиляється валідатором ===")
    d = scripted([
        {"action": "search_google", "arguments": {"q": "git rebase"},
         "decision_summary": "Search the web."},
        {"action": "lookup_git_command", "arguments": {"name": "rebase"},
         "decision_summary": "Fix: use the allowed action."},
        {"action": "finish", "arguments": {"answer": "rebase переносить коміти."},
         "decision_summary": "Enough data."},
    ])
    s = run_agent("Що таке rebase?", decide=d)
    save_trace(s, prefix="demo_rejected_action", source="scripted")


def demo_max_steps():
    print("\n=== DEMO 3: відмова — зупинка за MAX_STEPS (мета недосяжна) ===")
    endless = lambda goal, obs, step, max_steps: {
        "action": "lookup_git_command", "arguments": {"name": "merge"},
        "decision_summary": "Check merge again."}
    s = run_agent("Мета недосяжна", decide=endless, max_steps=3)
    save_trace(s, prefix="demo_max_steps", source="scripted")


if __name__ == "__main__":
    demo_multistep()
    demo_rejected_action()
    demo_max_steps()
