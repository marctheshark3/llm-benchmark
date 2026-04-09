"""Regex match scorer."""

import re
from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.agent import RunTrace
from capability.tasks_loader import Task


class RegexMatchScorer(Scorer):
    """Score by matching regex patterns against the final output."""

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        text = trace.final_text or ""
        mode = data.get("mode", "all")  # "all" or "any"
        patterns = data.get("patterns", [])

        if not patterns:
            return ScoreResult(passed=False, score=0.0, details={"error": "No patterns defined"})

        results = []
        for p in patterns:
            pattern = p if isinstance(p, str) else p.get("pattern", "")
            flags_list = p.get("flags", []) if isinstance(p, dict) else []
            desc = p.get("description", pattern) if isinstance(p, dict) else pattern

            # Build regex flags
            flags = 0
            for f in flags_list:
                flags |= getattr(re, f, 0)

            try:
                matched = bool(re.search(pattern, text, flags))
            except re.error as e:
                results.append({"pattern": desc, "matched": False, "error": str(e)})
                continue

            results.append({"pattern": desc, "matched": matched})

        matched_count = sum(1 for r in results if r.get("matched"))
        total = len(results)

        if mode == "all":
            passed = matched_count == total
        else:  # "any"
            passed = matched_count > 0

        score = matched_count / total if total > 0 else 0.0

        return ScoreResult(
            passed=passed,
            score=score,
            details={"mode": mode, "results": results},
        )
