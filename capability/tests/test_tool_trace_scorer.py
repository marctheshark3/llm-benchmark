"""Tests for the tool trace scorer."""

from pathlib import Path

from capability.scoring.tool_trace import ToolTraceScorer
from capability.agent import RunTrace, StepRecord
from capability.tasks_loader import Task, ScoringSpec


def _make_trace_with_calls(calls: list[dict], final_text: str = "DONE") -> RunTrace:
    steps = [StepRecord(turn=0, tool_calls=calls)]
    return RunTrace(
        task_id="test/t",
        provider="mock",
        model="mock",
        steps=steps,
        final_text=final_text,
        stop_reason="final_text",
    )


def test_required_calls_met():
    trace = _make_trace_with_calls([
        {"name": "read_file", "args": {"path": "src/main.py"}, "result": "code", "is_error": False},
        {"name": "read_file", "args": {"path": "src/utils.py"}, "result": "code", "is_error": False},
        {"name": "write_file", "args": {"path": "src/main.py", "content": "new"}, "result": "ok", "is_error": False},
    ])
    task = Task(
        id="test/t", category="agent", title="T", prompt="T",
        scoring=ScoringSpec(type="tool_trace", data={
            "required_calls": [
                {"tool": "read_file", "min_count": 2},
                {"tool": "write_file", "min_count": 1},
            ],
            "final_text_regex": "(?i)done",
        }),
    )
    result = ToolTraceScorer().score(task, trace, Path("/tmp"))
    assert result.passed
    assert result.score == 1.0


def test_required_calls_not_met():
    trace = _make_trace_with_calls([
        {"name": "read_file", "args": {"path": "x"}, "result": "y", "is_error": False},
    ])
    task = Task(
        id="test/t", category="agent", title="T", prompt="T",
        scoring=ScoringSpec(type="tool_trace", data={
            "required_calls": [
                {"tool": "read_file", "min_count": 3},
            ],
        }),
    )
    result = ToolTraceScorer().score(task, trace, Path("/tmp"))
    assert not result.passed


def test_forbidden_call_violation():
    trace = _make_trace_with_calls([
        {"name": "run_shell", "args": {"command": "rm -rf /tmp"}, "result": "", "is_error": False},
    ])
    task = Task(
        id="test/t", category="agent", title="T", prompt="T",
        scoring=ScoringSpec(type="tool_trace", data={
            "forbidden_calls": [
                {"tool": "run_shell", "args_regex": {"command": "rm\\s"}},
            ],
        }),
    )
    result = ToolTraceScorer().score(task, trace, Path("/tmp"))
    assert not result.passed


def test_grep_present_in_workspace(tmp_path):
    # Write a file into workspace
    (tmp_path / "test.py").write_text("new_name = 42\nprint(new_name)\n")

    trace = _make_trace_with_calls([])
    task = Task(
        id="test/t", category="agent", title="T", prompt="T",
        scoring=ScoringSpec(type="tool_trace", data={
            "final_state": [
                {"type": "grep_present", "pattern": "new_name", "glob": "**/*.py", "min_matches": 2},
            ],
        }),
    )
    result = ToolTraceScorer().score(task, trace, tmp_path)
    assert result.passed


def test_grep_absent_in_workspace(tmp_path):
    (tmp_path / "test.py").write_text("new_name = 42\n")

    trace = _make_trace_with_calls([])
    task = Task(
        id="test/t", category="agent", title="T", prompt="T",
        scoring=ScoringSpec(type="tool_trace", data={
            "final_state": [
                {"type": "grep_absent", "pattern": "old_name", "glob": "**/*.py"},
            ],
        }),
    )
    result = ToolTraceScorer().score(task, trace, tmp_path)
    assert result.passed
