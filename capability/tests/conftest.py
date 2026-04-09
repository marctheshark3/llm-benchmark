"""Shared test fixtures for capability benchmark tests."""

import tempfile
from pathlib import Path

import pytest

from capability.providers.base import (
    Provider, CompletionResult, Message, TextBlock, ToolUseBlock, ToolSpec,
)
from capability.tools.registry import ToolSet, ToolImpl, ToolContext, ToolResult


class MockProvider(Provider):
    """A provider that returns scripted responses for testing."""

    name = "mock"
    model = "mock-model"
    supports_tools = True

    def __init__(self, responses: list[CompletionResult] | None = None, callable_fn=None):
        """
        Args:
            responses: List of canned CompletionResults to return in order.
            callable_fn: Optional function(messages, tools) -> CompletionResult.
        """
        self._responses = list(responses) if responses else []
        self._callable = callable_fn
        self.call_count = 0
        self.last_messages = []

    def complete(self, messages, tools=None, system=None, max_tokens=1024,
                 temperature=0.0, stop_sequences=None):
        self.call_count += 1
        self.last_messages = messages

        if self._callable:
            return self._callable(messages, tools)

        if not self._responses:
            return CompletionResult(
                message=Message(role="assistant", content=[TextBlock(text="(no more scripted responses)")]),
                stop_reason="end_turn",
            )

        return self._responses.pop(0)


@pytest.fixture
def mock_provider():
    """Create a MockProvider factory."""
    def _factory(responses=None, callable_fn=None):
        return MockProvider(responses=responses, callable_fn=callable_fn)
    return _factory


@pytest.fixture
def tmp_workspace(tmp_path):
    """Provide a clean temporary workspace directory."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ws


@pytest.fixture
def minimal_toolset():
    """A minimal toolset with simple echo and add tools."""
    ts = ToolSet("test")

    def echo(args, ctx):
        return ToolResult(content=args.get("text", ""))

    def add(args, ctx):
        return ToolResult(content=str(args.get("a", 0) + args.get("b", 0)))

    ts.register(ToolImpl(
        spec=ToolSpec(
            name="echo",
            description="Echo text back",
            input_schema={
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        ),
        callable=echo,
    ))
    ts.register(ToolImpl(
        spec=ToolSpec(
            name="add",
            description="Add two numbers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                },
                "required": ["a", "b"],
            },
        ),
        callable=add,
    ))
    return ts
