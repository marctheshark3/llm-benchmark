"""JSON Schema validation scorer."""

from pathlib import Path

from capability.scoring.base import Scorer, ScoreResult
from capability.scoring.extractors import extract_json
from capability.agent import RunTrace
from capability.tasks_loader import Task


class JsonSchemaScorer(Scorer):
    """Score by validating output against a JSON Schema."""

    def score(self, task: Task, trace: RunTrace, workspace: Path) -> ScoreResult:
        data = task.scoring.data
        schema = data.get("schema")
        if not schema:
            return ScoreResult(passed=False, score=0.0, details={"error": "No schema defined"})

        text = trace.final_text or ""
        parsed = extract_json(text)

        if parsed is None:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "Could not parse JSON from output", "raw": text[:500]},
            )

        try:
            import jsonschema
            jsonschema.validate(instance=parsed, schema=schema)
            return ScoreResult(
                passed=True, score=1.0,
                details={"valid": True},
            )
        except ImportError:
            return ScoreResult(
                passed=False, score=0.0,
                details={"error": "jsonschema package not installed"},
            )
        except jsonschema.ValidationError as e:
            return ScoreResult(
                passed=False, score=0.0,
                details={"valid": False, "error": e.message, "path": list(e.absolute_path)},
            )
