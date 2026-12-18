from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentState:
    """Знімок стану виконання агента на поточному кроці."""

    goal: str
    observations: list[str] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    step: int = 0
    llm_calls: int = 0
    actions: int = 0
    tokens: int = 0
    saved_notes: list[str] = field(default_factory=list)   # нотатки, записані в Inbox/ після підтвердження людини
    finished: bool = False
    final_answer: str | None = None
    stop_reason: str | None = None
