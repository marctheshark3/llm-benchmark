"""Base classes for scoring."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from capability.agent import RunTrace
from capability.tasks_loader import Task


@dataclass
class ScoreResult:
    """Result of scoring a task execution."""
    passed: bool = False
    score: float = 0.0
    details: dict = field(default_factory=dict)
    reasoning: str | None = None


class Scorer(ABC):
    """Abstract base class for scorers."""

    @abstractmethod
    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        """Score a task execution.

        Args:
            task: The task definition.
            trace: The execution trace.
            workspace: The workspace directory (post-execution state).
        """
        ...
