"""Tests for all scorers."""

import pytest
from pathlib import Path

from capability.scoring.base import ScoreResult
from capability.scoring.exact_match import ExactMatchScorer
from capability.scoring.regex_match import RegexMatchScorer
from capability.scoring.json_schema_scorer import JsonSchemaScorer
from capability.scoring.extractors import extract_code_block, extract_json, extract_field
from capability.agent import RunTrace, StepRecord
from capability.tasks_loader import Task, ScoringSpec


def _make_trace(final_text: str, steps=None) -> RunTrace:
    return RunTrace(
        task_id="test/t1",
        provider="mock",
        model="mock",
        final_text=final_text,
        stop_reason="final_text",
        steps=steps or [],
    )


def _make_task(scoring_type: str, scoring_data: dict) -> Task:
    return Task(
        id="test/t1",
        category="coding",
        title="Test",
        prompt="Test prompt",
        scoring=ScoringSpec(type=scoring_type, data=scoring_data),
    )


# --- Extractors ---

class TestExtractors:
    def test_extract_code_block_python(self):
        text = 'Here is the code:\n```python\ndef hello():\n    pass\n```\nDone.'
        assert extract_code_block(text, "python") == "def hello():\n    pass"

    def test_extract_code_block_fallback(self):
        text = 'Result:\n```\nx = 1\n```'
        assert extract_code_block(text) == "x = 1"

    def test_extract_code_block_raw(self):
        text = "def hello():\n    pass"
        assert extract_code_block(text) == "def hello():\n    pass"

    def test_extract_json_raw(self):
        assert extract_json('{"a": 1}') == {"a": 1}

    def test_extract_json_fenced(self):
        text = 'Here:\n```json\n{"a": 1}\n```'
        assert extract_json(text) == {"a": 1}

    def test_extract_json_embedded(self):
        text = 'The answer is {"start": "11:00"} above.'
        result = extract_json(text)
        assert result == {"start": "11:00"}

    def test_extract_json_array(self):
        assert extract_json("[1, 2, 3]") == [1, 2, 3]

    def test_extract_field_nested(self):
        obj = {"a": {"b": {"c": 42}}}
        assert extract_field(obj, "a.b.c") == 42

    def test_extract_field_missing(self):
        assert extract_field({"a": 1}, "b") is None


# --- Exact Match ---

class TestExactMatch:
    def test_exact_match_string(self):
        task = _make_task("exact_match", {"expected": "42"})
        trace = _make_trace("42")
        result = ExactMatchScorer().score(task, trace, Path("/tmp"))
        assert result.passed
        assert result.score == 1.0

    def test_exact_match_field(self):
        task = _make_task("exact_match", {"field": "start", "allowed": ["11:00", "15:00"]})
        trace = _make_trace('{"start": "11:00", "end": "12:00"}')
        result = ExactMatchScorer().score(task, trace, Path("/tmp"))
        assert result.passed

    def test_exact_match_tolerance(self):
        task = _make_task("exact_match", {"field": "value", "expected": 687.5, "tolerance": 1.0})
        trace = _make_trace('{"value": 687.5, "unit": "grams"}')
        result = ExactMatchScorer().score(task, trace, Path("/tmp"))
        assert result.passed

    def test_exact_match_fail(self):
        task = _make_task("exact_match", {"expected": "hello"})
        trace = _make_trace("goodbye")
        result = ExactMatchScorer().score(task, trace, Path("/tmp"))
        assert not result.passed


# --- Regex Match ---

class TestRegexMatch:
    def test_all_mode(self):
        task = _make_task("regex_match", {
            "mode": "all",
            "patterns": [
                {"pattern": "hello"},
                {"pattern": "world"},
            ],
        })
        trace = _make_trace("hello world")
        result = RegexMatchScorer().score(task, trace, Path("/tmp"))
        assert result.passed
        assert result.score == 1.0

    def test_any_mode(self):
        task = _make_task("regex_match", {
            "mode": "any",
            "patterns": [
                {"pattern": "hello"},
                {"pattern": "missing"},
            ],
        })
        trace = _make_trace("hello there")
        result = RegexMatchScorer().score(task, trace, Path("/tmp"))
        assert result.passed
        assert result.score == 0.5

    def test_all_mode_fail(self):
        task = _make_task("regex_match", {
            "mode": "all",
            "patterns": [{"pattern": "hello"}, {"pattern": "missing"}],
        })
        trace = _make_trace("hello there")
        result = RegexMatchScorer().score(task, trace, Path("/tmp"))
        assert not result.passed


# --- JSON Schema ---

class TestJsonSchema:
    def test_valid_schema(self):
        task = _make_task("json_schema", {
            "schema": {
                "type": "object",
                "required": ["name", "age"],
                "properties": {
                    "name": {"type": "string"},
                    "age": {"type": "integer"},
                },
            },
        })
        trace = _make_trace('{"name": "Alice", "age": 30}')
        result = JsonSchemaScorer().score(task, trace, Path("/tmp"))
        assert result.passed

    def test_invalid_schema(self):
        task = _make_task("json_schema", {
            "schema": {
                "type": "object",
                "required": ["name"],
                "properties": {"name": {"type": "string"}},
            },
        })
        trace = _make_trace('{"age": 30}')
        result = JsonSchemaScorer().score(task, trace, Path("/tmp"))
        assert not result.passed
