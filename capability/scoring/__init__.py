"""Scoring registry for capability benchmarks."""

from capability.scoring.base import Scorer, ScoreResult

_SCORERS = {}


def _register_all():
    """Lazy registration of all scorers."""
    if _SCORERS:
        return
    from capability.scoring.exact_match import ExactMatchScorer
    from capability.scoring.regex_match import RegexMatchScorer
    from capability.scoring.json_schema_scorer import JsonSchemaScorer
    from capability.scoring.unit_tests import UnitTestsScorer
    from capability.scoring.tool_trace import ToolTraceScorer
    from capability.scoring.rubric_judge import RubricJudgeScorer
    from capability.scoring.composite import CompositeScorer

    _SCORERS["exact_match"] = ExactMatchScorer
    _SCORERS["regex_match"] = RegexMatchScorer
    _SCORERS["json_schema"] = JsonSchemaScorer
    _SCORERS["unit_tests"] = UnitTestsScorer
    _SCORERS["tool_trace"] = ToolTraceScorer
    _SCORERS["rubric_judge"] = RubricJudgeScorer
    _SCORERS["composite"] = CompositeScorer


def get_scorer(type_name: str, **kwargs) -> Scorer:
    """Get a scorer instance by type name."""
    _register_all()
    if type_name not in _SCORERS:
        raise ValueError(f"Unknown scorer type: {type_name!r}. Available: {list(_SCORERS.keys())}")
    return _SCORERS[type_name](**kwargs)
