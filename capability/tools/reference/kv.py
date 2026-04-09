"""Simple in-memory key-value store tools."""

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult
import json


def _ensure_kv(ctx: ToolContext) -> dict:
    if "kv" not in ctx.state:
        ctx.state["kv"] = {}
    return ctx.state["kv"]


def _kv_get(args: dict, ctx: ToolContext) -> ToolResult:
    kv = _ensure_kv(ctx)
    key = args["key"]
    if key not in kv:
        return ToolResult(content=f"Key {key!r} not found", is_error=True)
    value = kv[key]
    return ToolResult(content=json.dumps(value) if not isinstance(value, str) else value)


def _kv_set(args: dict, ctx: ToolContext) -> ToolResult:
    kv = _ensure_kv(ctx)
    key = args["key"]
    value = args["value"]
    kv[key] = value
    return ToolResult(content=f"Set {key!r}")


def _kv_list(args: dict, ctx: ToolContext) -> ToolResult:
    kv = _ensure_kv(ctx)
    if not kv:
        return ToolResult(content="(empty store)")
    return ToolResult(content="\n".join(sorted(kv.keys())))


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="kv_get",
            description="Get a value from the key-value store.",
            input_schema={
                "type": "object",
                "properties": {"key": {"type": "string", "description": "Key to look up"}},
                "required": ["key"],
            },
        ),
        callable=_kv_get,
    ))
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="kv_set",
            description="Set a value in the key-value store.",
            input_schema={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Key to set"},
                    "value": {"type": "string", "description": "Value to store"},
                },
                "required": ["key", "value"],
            },
        ),
        callable=_kv_set,
    ))
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="kv_list",
            description="List all keys in the key-value store.",
            input_schema={"type": "object", "properties": {}},
        ),
        callable=_kv_list,
    ))
