"""Shell command execution tool with allowlisted commands."""

import shlex

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult

ALLOWED_COMMANDS = {"ls", "cat", "grep", "head", "tail", "wc", "sort", "find", "echo", "python", "pytest", "diff"}


def _run_shell(args: dict, ctx: ToolContext) -> ToolResult:
    command = args["command"].strip()
    if not command:
        return ToolResult(content="Empty command", is_error=True)

    try:
        parts = shlex.split(command)
    except ValueError as e:
        return ToolResult(content=f"Invalid command syntax: {e}", is_error=True)

    base_cmd = parts[0].split("/")[-1]  # handle /usr/bin/python etc.
    if base_cmd not in ALLOWED_COMMANDS:
        return ToolResult(
            content=f"Command {base_cmd!r} is not allowed. Allowed: {', '.join(sorted(ALLOWED_COMMANDS))}",
            is_error=True,
        )

    from capability.sandbox import run_shell_command
    result = run_shell_command(
        command=command,
        workdir=ctx.workspace,
        timeout_s=args.get("timeout", 30.0),
    )
    output = ""
    if result.stdout:
        output += result.stdout
    if result.stderr:
        output += ("\n" if output else "") + f"[stderr]: {result.stderr}"
    if result.timed_out:
        output += "\n[Execution timed out]"
    if result.returncode != 0 and not result.timed_out:
        return ToolResult(content=output or f"Exit code: {result.returncode}", is_error=True)
    return ToolResult(content=output or "(no output)")


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="run_shell",
            description=(
                "Execute a shell command in the workspace directory. "
                f"Allowed commands: {', '.join(sorted(ALLOWED_COMMANDS))}."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute"},
                    "timeout": {"type": "number", "description": "Timeout in seconds (default 30)", "default": 30},
                },
                "required": ["command"],
            },
        ),
        callable=_run_shell,
    ))
