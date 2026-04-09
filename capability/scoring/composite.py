"""Composite scorer: weighted combination of multiple scorers."""

from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.agent import RunTrace
from capability.tasks_loader import Task, ScoringSpec


class CompositeScorer(Scorer):
    """Combine multiple scorers with weighted scores."""

    def __init__(self, **kwargs):
        self._kwargs = kwargs

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        components = data.get("components", [])
        threshold = data.get("threshold", 0.5)

        if not components:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "No components defined in composite scorer"},
            )

        from capability.scoring import get_scorer

        total_weight = 0.0
        weighted_sum = 0.0
        component_results = []

        for comp in components:
            comp_type = comp["type"]
            comp_weight = comp.get("weight", 1.0)
            comp_data = comp.get("data", {})

            # Create a temporary task with this component's scoring
            temp_task = Task(
                id=task.id,
                category=task.category,
                title=task.title,
                prompt=task.prompt,
                system=task.system,
                tool_schemas=task.tool_schemas,
                max_steps=task.max_steps,
                timeout_s=task.timeout_s,
                max_tokens=task.max_tokens,
                scoring=ScoringSpec(type=comp_type, data=comp_data),
                tags=task.tags,
            )

            scorer = get_scorer(comp_type, **self._kwargs)
            result = scorer.score(temp_task, trace, workspace)

            component_results.append({
                "type": comp_type,
                "weight": comp_weight,
                "score": result.score,
                "passed": result.passed,
                "details": result.details,
                "reasoning": result.reasoning,
            })

            weighted_sum += comp_weight * result.score
            total_weight += comp_weight

        final_score = weighted_sum / total_weight if total_weight > 0 else 0.0
        passed = final_score >= threshold

        return ScoreResult(
            passed=passed,
            score=final_score,
            details={
                "components": component_results,
                "threshold": threshold,
            },
        )
