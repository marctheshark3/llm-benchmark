"""Agent loop: run a task through a provider with tool-calling support."""

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from capability.providers.base import (
    Provider, Message, TextBlock, ToolUseBlock, ToolResultBlock, ToolSpec,
)
from capability.tools.registry import ToolSet, ToolContext, ToolResult
from capability.tasks_loader import Task
from capability.logging_util import log_info, log_warn


@dataclass
class StepRecord:
    """Record of a single agent turn."""
    turn: int
    assistant_blocks: list = field(default_factory=list)
    tool_calls: list = field(default_factory=list)  # [{id, name, args, result, is_error, latency_ms}]
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class RunTrace:
    """Complete trace of a task execution."""
    task_id: str
    provider: str
    model: str
    steps: list[StepRecord] = field(default_factory=list)
    final_text: str | None = None
    stop_reason: str = ""  # "final_text", "max_steps", "timeout", "error"
    total_latency_ms: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float | None = None
    error: str | None = None

    def to_dict(self) -> dict:
        """Serialize to dict for JSON output."""
        return {
            "task_id": self.task_id,
            "provider": self.provider,
            "model": self.model,
            "steps": [
                {
                    "turn": s.turn,
                    "tool_calls": s.tool_calls,
                    "latency_ms": s.latency_ms,
                    "input_tokens": s.input_tokens,
                    "output_tokens": s.output_tokens,
                }
                for s in self.steps
            ],
            "final_text": self.final_text,
            "stop_reason": self.stop_reason,
            "total_latency_ms": self.total_latency_ms,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_cost_usd": self.total_cost_usd,
            "error": self.error,
        }


def _setup_workspace(task: Task, workspace: Path) -> None:
    """Copy workspace fixture into the workspace directory if specified."""
    if task.workspace_fixture:
        from capability.config import TASKS_DIR
        fixture_path = TASKS_DIR / task.workspace_fixture
        if not fixture_path.exists():
            raise FileNotFoundError(
                f"Workspace fixture not found: {fixture_path}"
            )
        # Copy fixture contents into workspace
        for item in fixture_path.iterdir():
            dest = workspace / item.name
            if item.is_dir():
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)


def _setup_state(task: Task) -> dict:
    """Initialize tool context state from task configuration."""
    state = {}
    # Set up HTTP mock fixtures
    if task.http_fixtures:
        state["http_fixtures"] = task.http_fixtures
    # Set up initial KV store for agent tasks
    if task.scoring and task.scoring.data:
        initial_kv = task.scoring.data.get("initial_kv")
        if initial_kv:
            state["kv"] = dict(initial_kv)
    return state


def run_task(
    task: Task,
    provider: Provider,
    toolset: ToolSet,
    workspace: Path,
) -> RunTrace:
    """Execute a task through the agent loop.

    Args:
        task: The task to run.
        provider: The LLM provider.
        toolset: The toolset for tool invocations.
        workspace: Temp directory for this task run.
    """
    trace = RunTrace(
        task_id=task.id,
        provider=provider.name,
        model=provider.model,
    )

    try:
        # Set up workspace and state
        _setup_workspace(task, workspace)
        state = _setup_state(task)

        # Resolve tool specs
        tool_specs = []
        if task.tool_schemas:
            tool_specs = toolset.specs_for(task.tool_schemas)

        # Build initial message
        messages: list[Message] = [
            Message(role="user", content=[TextBlock(text=task.prompt)])
        ]

        ctx = ToolContext(
            workspace=workspace,
            budget={"calls_remaining": task.max_steps * 10, "deadline": time.monotonic() + task.timeout_s},
            state=state,
        )

        total_cost = 0.0
        start_time = time.monotonic()

        for turn in range(task.max_steps):
            # Timeout check
            elapsed = time.monotonic() - start_time
            if elapsed > task.timeout_s:
                trace.stop_reason = "timeout"
                break

            # Call provider
            try:
                result = provider.complete(
                    messages=messages,
                    tools=tool_specs if tool_specs else None,
                    system=task.system,
                    max_tokens=task.max_tokens,
                )
            except Exception as e:
                trace.error = f"{type(e).__name__}: {e}"
                trace.stop_reason = "error"
                break

            # Record step
            step = StepRecord(
                turn=turn,
                assistant_blocks=[
                    {"type": b.type, **({"text": b.text} if isinstance(b, TextBlock) else {"name": b.name, "id": b.id, "input": b.input} if isinstance(b, ToolUseBlock) else {})}
                    for b in result.message.content
                ],
                latency_ms=result.latency_ms,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            )

            # Update totals
            trace.total_input_tokens += result.input_tokens
            trace.total_output_tokens += result.output_tokens
            if result.cost_usd:
                total_cost += result.cost_usd

            # Append assistant message to history
            messages.append(result.message)

            # Extract tool use blocks
            tool_use_blocks = [b for b in result.message.content if isinstance(b, ToolUseBlock)]

            if not tool_use_blocks:
                # No tool calls — extract final text
                text_parts = [b.text for b in result.message.content if isinstance(b, TextBlock)]
                trace.final_text = "\n".join(text_parts)
                trace.stop_reason = "final_text"
                trace.steps.append(step)
                break

            # Execute tool calls
            tool_results = []
            for tool_block in tool_use_blocks:
                tc_start = time.perf_counter()
                try:
                    tool_result = toolset.invoke(tool_block.name, tool_block.input, ctx)
                except Exception as e:
                    tool_result = ToolResult(content=f"Error: {e}", is_error=True)
                tc_ms = (time.perf_counter() - tc_start) * 1000

                # Serialize result content
                result_content = tool_result.content
                if not isinstance(result_content, str):
                    result_content = json.dumps(result_content)

                step.tool_calls.append({
                    "id": tool_block.id,
                    "name": tool_block.name,
                    "args": tool_block.input,
                    "result": result_content,
                    "is_error": tool_result.is_error,
                    "latency_ms": tc_ms,
                })

                tool_results.append(ToolResultBlock(
                    tool_use_id=tool_block.id,
                    content=result_content,
                    is_error=tool_result.is_error,
                ))

            trace.steps.append(step)

            # Append tool results as user message
            messages.append(Message(role="user", content=tool_results))

        else:
            # Loop completed without break — hit max_steps
            if not trace.stop_reason:
                trace.stop_reason = "max_steps"
                # Try to extract any text from the last response
                if messages and messages[-1].role == "assistant":
                    text_parts = [
                        b.text for b in messages[-1].content if isinstance(b, TextBlock)
                    ]
                    if text_parts:
                        trace.final_text = "\n".join(text_parts)

        trace.total_latency_ms = (time.monotonic() - start_time) * 1000
        trace.total_cost_usd = total_cost if total_cost > 0 else None

    except Exception as e:
        trace.error = f"{type(e).__name__}: {e}"
        trace.stop_reason = "error"

    return trace
