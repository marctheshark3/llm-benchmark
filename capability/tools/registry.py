"""Tool registry: ToolImpl, ToolSet, and global toolset registry."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from capability.providers.base import ToolSpec


@dataclass
class ToolContext:
    """Context passed to every tool invocation."""
    workspace: Path
    budget: dict = field(default_factory=lambda: {"calls_remaining": 100, "deadline": None})
    state: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    """Result returned by a tool callable."""
    content: Any = ""
    is_error: bool = False


@dataclass
class ToolImpl:
    """A tool implementation: schema + callable."""
    spec: ToolSpec
    callable: Callable[[dict, ToolContext], ToolResult]


class ToolSet:
    """A named collection of tool implementations."""

    def __init__(self, name: str):
        self.name = name
        self._tools: dict[str, ToolImpl] = {}

    def register(self, impl: ToolImpl) -> None:
        self._tools[impl.spec.name] = impl

    def get(self, name: str) -> ToolImpl:
        if name not in self._tools:
            raise KeyError(f"Tool {name!r} not found in toolset {self.name!r}. "
                           f"Available: {list(self._tools.keys())}")
        return self._tools[name]

    def specs_for(self, names: list[str]) -> list[ToolSpec]:
        """Return ToolSpecs for the given tool names."""
        specs = []
        for name in names:
            tool = self.get(name)
            specs.append(tool.spec)
        return specs

    def invoke(self, name: str, args: dict, ctx: ToolContext) -> ToolResult:
        """Invoke a tool by name with given arguments."""
        tool = self.get(name)
        if ctx.budget.get("calls_remaining", 1) <= 0:
            return ToolResult(content="Tool call budget exhausted", is_error=True)
        ctx.budget["calls_remaining"] = ctx.budget.get("calls_remaining", 1) - 1
        try:
            return tool.callable(args, ctx)
        except Exception as e:
            return ToolResult(content=f"Tool error: {type(e).__name__}: {e}", is_error=True)

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)


# Global registry of toolsets
_TOOLSETS: dict[str, ToolSet] = {}


def register_toolset(ts: ToolSet) -> None:
    """Register a toolset globally."""
    _TOOLSETS[ts.name] = ts


def get_toolset(name: str) -> ToolSet:
    """Get a registered toolset by name."""
    # Lazy-load reference toolset
    if name == "reference" and "reference" not in _TOOLSETS:
        import capability.tools.reference  # noqa: F401
    if name not in _TOOLSETS:
        raise KeyError(f"Toolset {name!r} not registered. Available: {list(_TOOLSETS.keys())}")
    return _TOOLSETS[name]


def list_toolsets() -> list[str]:
    """List all registered toolset names."""
    # Ensure reference is loaded
    if "reference" not in _TOOLSETS:
        try:
            import capability.tools.reference  # noqa: F401
        except Exception:
            pass
    return list(_TOOLSETS.keys())
