"""Virtual filesystem tools scoped to workspace directory."""

import os
from pathlib import Path

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult


def _resolve_safe(workspace: Path, path_str: str) -> Path:
    """Resolve a path safely within workspace, preventing directory traversal."""
    resolved = (workspace / path_str).resolve()
    if not str(resolved).startswith(str(workspace.resolve())):
        raise ValueError(f"Path {path_str!r} escapes workspace")
    return resolved


def _read_file(args: dict, ctx: ToolContext) -> ToolResult:
    path = _resolve_safe(ctx.workspace, args["path"])
    if not path.exists():
        return ToolResult(content=f"File not found: {args['path']}", is_error=True)
    if not path.is_file():
        return ToolResult(content=f"Not a file: {args['path']}", is_error=True)
    try:
        content = path.read_text(encoding="utf-8")
        return ToolResult(content=content)
    except Exception as e:
        return ToolResult(content=f"Error reading file: {e}", is_error=True)


def _list_dir(args: dict, ctx: ToolContext) -> ToolResult:
    path = _resolve_safe(ctx.workspace, args.get("path", "."))
    if not path.exists():
        return ToolResult(content=f"Directory not found: {args.get('path', '.')}", is_error=True)
    if not path.is_dir():
        return ToolResult(content=f"Not a directory: {args.get('path', '.')}", is_error=True)
    entries = []
    for entry in sorted(path.iterdir()):
        kind = "dir" if entry.is_dir() else "file"
        entries.append(f"{kind}: {entry.relative_to(ctx.workspace)}")
    return ToolResult(content="\n".join(entries) if entries else "(empty directory)")


def _write_file(args: dict, ctx: ToolContext) -> ToolResult:
    path = _resolve_safe(ctx.workspace, args["path"])
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(args["content"], encoding="utf-8")
        return ToolResult(content=f"Written {len(args['content'])} bytes to {args['path']}")
    except Exception as e:
        return ToolResult(content=f"Error writing file: {e}", is_error=True)


def _apply_patch(args: dict, ctx: ToolContext) -> ToolResult:
    path = _resolve_safe(ctx.workspace, args["path"])
    if not path.exists():
        return ToolResult(content=f"File not found: {args['path']}", is_error=True)
    try:
        content = path.read_text(encoding="utf-8")
        old = args["old_string"]
        new = args["new_string"]
        if old not in content:
            return ToolResult(content=f"String to replace not found in {args['path']}", is_error=True)
        content = content.replace(old, new, 1)
        path.write_text(content, encoding="utf-8")
        return ToolResult(content=f"Patched {args['path']}")
    except Exception as e:
        return ToolResult(content=f"Error patching file: {e}", is_error=True)


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="read_file",
            description="Read the contents of a file in the workspace.",
            input_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative path to the file"}},
                "required": ["path"],
            },
        ),
        callable=_read_file,
    ))
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="list_dir",
            description="List entries in a directory within the workspace.",
            input_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Relative path to list (default: root)", "default": "."}},
            },
        ),
        callable=_list_dir,
    ))
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="write_file",
            description="Write content to a file in the workspace. Creates parent directories as needed.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path for the file"},
                    "content": {"type": "string", "description": "Content to write"},
                },
                "required": ["path", "content"],
            },
        ),
        callable=_write_file,
    ))
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="apply_patch",
            description="Replace the first occurrence of old_string with new_string in a file.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file"},
                    "old_string": {"type": "string", "description": "Text to find"},
                    "new_string": {"type": "string", "description": "Replacement text"},
                },
                "required": ["path", "old_string", "new_string"],
            },
        ),
        callable=_apply_patch,
    ))
