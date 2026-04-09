"""Tests for the agent loop."""

import pytest
from pathlib import Path

from capability.providers.base import (
    CompletionResult, Message, TextBlock, ToolUseBlock, ToolSpec,
)
from capability.agent import run_task, RunTrace
from capability.tasks_loader import Task, ScoringSpec


def test_immediate_final_text(tmp_path, mock_provider, minimal_toolset):
    """Model responds with text immediately, no tool calls."""
    provider = mock_provider(responses=[
        CompletionResult(
            message=Message(role="assistant", content=[TextBlock(text="The answer is 42")]),
            stop_reason="end_turn",
            input_tokens=10,
            output_tokens=5,
        ),
    ])

    task = Task(
        id="test/simple", category="coding", title="Simple",
        prompt="What is 6*7?",
        scoring=ScoringSpec(type="exact_match", data={"expected": "42"}),
        max_steps=5, timeout_s=10,
    )

    trace = run_task(task, provider, minimal_toolset, tmp_path)
    assert trace.stop_reason == "final_text"
    assert trace.final_text == "The answer is 42"
    assert len(trace.steps) == 1
    assert provider.call_count == 1


def test_tool_use_then_final(tmp_path, mock_provider, minimal_toolset):
    """Model calls a tool, then responds with text."""
    provider = mock_provider(responses=[
        CompletionResult(
            message=Message(role="assistant", content=[
                TextBlock(text="Let me add those."),
                ToolUseBlock(id="tc_1", name="add", input={"a": 3, "b": 4}),
            ]),
            stop_reason="tool_use",
            input_tokens=15, output_tokens=10,
        ),
        CompletionResult(
            message=Message(role="assistant", content=[TextBlock(text="The sum is 7")]),
            stop_reason="end_turn",
            input_tokens=20, output_tokens=5,
        ),
    ])

    task = Task(
        id="test/tool", category="agent", title="Tool test",
        prompt="Add 3 and 4",
        tool_schemas=["add"],
        scoring=ScoringSpec(type="exact_match", data={}),
        max_steps=5, timeout_s=10,
    )

    trace = run_task(task, provider, minimal_toolset, tmp_path)
    assert trace.stop_reason == "final_text"
    assert trace.final_text == "The sum is 7"
    assert len(trace.steps) == 2
    assert len(trace.steps[0].tool_calls) == 1
    assert trace.steps[0].tool_calls[0]["name"] == "add"
    assert trace.steps[0].tool_calls[0]["result"] == "7"


def test_max_steps_reached(tmp_path, mock_provider, minimal_toolset):
    """Model keeps calling tools until max_steps."""
    def always_tool(messages, tools):
        return CompletionResult(
            message=Message(role="assistant", content=[
                ToolUseBlock(id="tc", name="echo", input={"text": "loop"}),
            ]),
            stop_reason="tool_use",
        )

    provider = mock_provider(callable_fn=always_tool)
    task = Task(
        id="test/loop", category="agent", title="Loop",
        prompt="Keep going", tool_schemas=["echo"],
        scoring=ScoringSpec(type="exact_match", data={}),
        max_steps=3, timeout_s=60,
    )

    trace = run_task(task, provider, minimal_toolset, tmp_path)
    assert trace.stop_reason == "max_steps"
    assert len(trace.steps) == 3


def test_provider_error(tmp_path, mock_provider, minimal_toolset):
    """Provider raises an exception."""
    def fail(messages, tools):
        raise RuntimeError("API down")

    provider = mock_provider(callable_fn=fail)
    task = Task(
        id="test/err", category="coding", title="Error",
        prompt="Test",
        scoring=ScoringSpec(type="exact_match", data={}),
        max_steps=1, timeout_s=10,
    )

    trace = run_task(task, provider, minimal_toolset, tmp_path)
    assert trace.stop_reason == "error"
    assert "API down" in trace.error
