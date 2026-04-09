"""Python code execution tool backed by Docker sandbox."""

from capability.providers.base import ToolSpec
from capability.tools.registry import ToolImpl, ToolSet, ToolContext, ToolResult


def _run_python(args: dict, ctx: ToolContext) -> ToolResult:
    from capability.sandbox import run_python
    result = run_python(
        code=args["code"],
        workdir=ctx.workspace,
        timeout_s=args.get("timeout", 10.0),
    )
    output = ""
    if result.stdout:
        output += result.stdout
    if result.stderr:
        output += ("\n" if output else "") + f"[stderr]: {result.stderr}"
    if result.timed_out:
        output += "\n[Execution timed out]"
    if result.oom:
        output += "\n[Out of memory]"
    if result.returncode != 0 and not result.timed_out:
        return ToolResult(content=output or f"Exit code: {result.returncode}", is_error=True)
    return ToolResult(content=output or "(no output)")


def register(toolset: ToolSet):
    toolset.register(ToolImpl(
        spec=ToolSpec(
            name="run_python",
            description="Execute Python code in an isolated Docker sandbox. Returns stdout/stderr.",
            input_schema={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python code to execute"},
                    "timeout": {"type": "number", "description": "Timeout in seconds (default 10)", "default": 10},
                },
                "required": ["code"],
            },
        ),
        callable=_run_python,
    ))
