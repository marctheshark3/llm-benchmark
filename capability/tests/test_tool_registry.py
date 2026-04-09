"""Tests for tool registry."""

import pytest
from pathlib import Path

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolSet, ToolImpl, ToolContext, ToolResult


def test_register_and_get():
    ts = ToolSet("test")

    def noop(args, ctx):
        return ToolResult(content="ok")

    impl = ToolImpl(
        spec=ToolSpec(name="noop", description="No-op", input_schema={"type": "object"}),
        callable=noop,
    )
    ts.register(impl)
    assert ts.get("noop") is impl
    assert "noop" in ts.list_tools()
    assert len(ts) == 1


def test_get_missing_raises():
    ts = ToolSet("test")
    with pytest.raises(KeyError, match="not found"):
        ts.get("nonexistent")


def test_specs_for():
    ts = ToolSet("test")
    for name in ["a", "b", "c"]:
        ts.register(ToolImpl(
            spec=ToolSpec(name=name, description=f"Tool {name}", input_schema={"type": "object"}),
            callable=lambda args, ctx: ToolResult(content=""),
        ))
    specs = ts.specs_for(["a", "c"])
    assert len(specs) == 2
    assert specs[0].name == "a"
    assert specs[1].name == "c"


def test_invoke_success():
    ts = ToolSet("test")

    def add(args, ctx):
        return ToolResult(content=str(args["a"] + args["b"]))

    ts.register(ToolImpl(
        spec=ToolSpec(name="add", description="Add", input_schema={"type": "object"}),
        callable=add,
    ))
    ctx = ToolContext(workspace=Path("/tmp"))
    result = ts.invoke("add", {"a": 3, "b": 4}, ctx)
    assert result.content == "7"
    assert not result.is_error


def test_invoke_error_handling():
    ts = ToolSet("test")

    def fail(args, ctx):
        raise ValueError("boom")

    ts.register(ToolImpl(
        spec=ToolSpec(name="fail", description="Fail", input_schema={"type": "object"}),
        callable=fail,
    ))
    ctx = ToolContext(workspace=Path("/tmp"))
    result = ts.invoke("fail", {}, ctx)
    assert result.is_error
    assert "boom" in result.content


def test_budget_exhaustion():
    ts = ToolSet("test")
    ts.register(ToolImpl(
        spec=ToolSpec(name="t", description="T", input_schema={"type": "object"}),
        callable=lambda args, ctx: ToolResult(content="ok"),
    ))
    ctx = ToolContext(workspace=Path("/tmp"), budget={"calls_remaining": 1})
    result1 = ts.invoke("t", {}, ctx)
    assert not result1.is_error
    result2 = ts.invoke("t", {}, ctx)
    assert result2.is_error
    assert "budget" in result2.content.lower()
