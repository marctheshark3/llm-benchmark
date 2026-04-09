"""Tests for provider schema adapter conversions."""

from capability.providers.base import ToolSpec, TextBlock, ToolUseBlock, ToolResultBlock, Message
from capability.providers.schema_adapter import (
    toolspec_to_anthropic,
    toolspec_to_ollama,
    anthropic_blocks_to_canonical,
    ollama_tool_calls_to_canonical,
    canonical_messages_to_anthropic,
    canonical_messages_to_ollama,
)


def test_toolspec_to_anthropic():
    spec = ToolSpec(name="calc", description="Calculate", input_schema={"type": "object", "properties": {"expr": {"type": "string"}}})
    result = toolspec_to_anthropic(spec)
    assert result["name"] == "calc"
    assert result["description"] == "Calculate"
    assert result["input_schema"]["properties"]["expr"]["type"] == "string"


def test_toolspec_to_ollama():
    spec = ToolSpec(name="calc", description="Calculate", input_schema={"type": "object", "properties": {"expr": {"type": "string"}}})
    result = toolspec_to_ollama(spec)
    assert result["type"] == "function"
    assert result["function"]["name"] == "calc"
    assert result["function"]["parameters"]["properties"]["expr"]["type"] == "string"


def test_anthropic_blocks_to_canonical():
    blocks = [
        {"type": "text", "text": "Hello"},
        {"type": "tool_use", "id": "tc_1", "name": "calc", "input": {"expr": "1+1"}},
    ]
    result = anthropic_blocks_to_canonical(blocks)
    assert len(result) == 2
    assert isinstance(result[0], TextBlock)
    assert result[0].text == "Hello"
    assert isinstance(result[1], ToolUseBlock)
    assert result[1].name == "calc"
    assert result[1].input == {"expr": "1+1"}


def test_ollama_tool_calls_to_canonical():
    calls = [
        {"function": {"name": "calc", "arguments": {"expr": "2+2"}}},
        {"function": {"name": "echo", "arguments": {"text": "hi"}}},
    ]
    result = ollama_tool_calls_to_canonical(calls, turn=3)
    assert len(result) == 2
    assert result[0].id == "call_3_0"
    assert result[0].name == "calc"
    assert result[1].id == "call_3_1"
    assert result[1].name == "echo"


def test_roundtrip_messages_anthropic():
    msgs = [
        Message(role="user", content=[TextBlock(text="hello")]),
        Message(role="assistant", content=[
            TextBlock(text="I'll help"),
            ToolUseBlock(id="tc_1", name="calc", input={"x": 1}),
        ]),
        Message(role="user", content=[
            ToolResultBlock(tool_use_id="tc_1", content="42"),
        ]),
    ]
    result = canonical_messages_to_anthropic(msgs)
    assert len(result) == 3
    assert result[0]["role"] == "user"
    assert result[1]["role"] == "assistant"
    assert result[1]["content"][1]["type"] == "tool_use"
    assert result[2]["content"][0]["type"] == "tool_result"
    assert result[2]["content"][0]["tool_use_id"] == "tc_1"


def test_roundtrip_messages_ollama():
    msgs = [
        Message(role="user", content=[TextBlock(text="hello")]),
        Message(role="assistant", content=[
            TextBlock(text="I'll help"),
            ToolUseBlock(id="tc_1", name="calc", input={"x": 1}),
        ]),
        Message(role="user", content=[
            ToolResultBlock(tool_use_id="tc_1", content="42"),
        ]),
    ]
    result = canonical_messages_to_ollama(msgs)
    assert len(result) == 3
    assert result[0]["role"] == "user"
    assert result[1]["role"] == "assistant"
    assert "tool_calls" in result[1]
    assert result[2]["role"] == "tool"
    assert result[2]["content"] == "42"
