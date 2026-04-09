"""Exact match scorer."""

from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.scoring.extractors import extract_json, extract_field
from capability.agent import RunTrace
from capability.tasks_loader import Task


class ExactMatchScorer(Scorer):
    """Score by exact match of a field or the entire output."""

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        text = trace.final_text or ""

        # If a field is specified, parse JSON and extract it
        field_path = data.get("field")
        if field_path:
            parsed = extract_json(text)
            if parsed is None:
                return ScoreResult(
                    passed=False, score=0.0,
                    details={"error": "Could not parse JSON from output"},
                )
            actual = extract_field(parsed, field_path)
        else:
            actual = text.strip()

        # Check against allowed values or expected value
        allowed = data.get("allowed")
        expected = data.get("expected")
        tolerance = data.get("tolerance", 0)

        if allowed is not None:
            # Allowed list — check if actual is in the list
            actual_str = str(actual)
            if actual_str in [str(a) for a in allowed]:
                return ScoreResult(passed=True, score=1.0, details={"matched": actual_str})
            # Try numeric comparison with tolerance
            try:
                actual_num = float(actual)
                for a in allowed:
                    if abs(actual_num - float(a)) <= tolerance:
                        return ScoreResult(passed=True, score=1.0, details={"matched": a})
            except (ValueError, TypeError):
                pass
            return ScoreResult(
                passed=False, score=0.0,
                details={"actual": actual, "allowed": allowed},
            )
        elif expected is not None:
            # Single expected value
            if tolerance > 0:
                try:
                    if abs(float(actual) - float(expected)) <= tolerance:
                        return ScoreResult(passed=True, score=1.0, details={"actual": actual, "expected": expected})
                except (ValueError, TypeError):
                    pass
            if str(actual).strip() == str(expected).strip():
                return ScoreResult(passed=True, score=1.0, details={"matched": True})
            return ScoreResult(
                passed=False, score=0.0,
                details={"actual": actual, "expected": expected},
            )

        return ScoreResult(passed=False, score=0.0, details={"error": "No expected or allowed values defined"})
