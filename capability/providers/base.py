"""Base provider abstraction and canonical message types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal, Union


@dataclass
class ToolSpec:
    """Tool definition that can be offered to a model."""
    name: str
    description: str
    input_schema: dict  # JSON Schema


@dataclass
class TextBlock:
    """A block of text content."""
    type: str = field(default="text", init=False)
    text: str = ""


@dataclass
class ToolUseBlock:
    """A request from the model to invoke a tool."""
    type: str = field(default="tool_use", init=False)
    id: str = ""
    name: str = ""
    input: dict = field(default_factory=dict)


@dataclass
class ToolResultBlock:
    """The result of a tool invocation, sent back to the model."""
    type: str = field(default="tool_result", init=False)
    tool_use_id: str = ""
    content: str = ""
    is_error: bool = False


Block = Union[TextBlock, ToolUseBlock, ToolResultBlock]


@dataclass
class Message:
    """A message in the conversation history."""
    role: str  # "user", "assistant", "system"
    content: list  # list of Block objects or plain strings


@dataclass
class CompletionResult:
    """Result from a provider completion call."""
    message: Message
    stop_reason: str  # "end_turn", "tool_use", "max_tokens", "error"
    input_tokens: int = 0
    output_tokens: int = 0
    raw: dict = field(default_factory=dict)
    latency_ms: float = 0.0
    cost_usd: float | None = None


class Provider(ABC):
    """Abstract base class for LLM providers."""

    name: str
    model: str
    supports_tools: bool = True

    @abstractmethod
    def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        stop_sequences: list[str] | None = None,
    ) -> CompletionResult:
        """Send a completion request to the model."""
        ...

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float | None:
        """Estimate cost in USD for the given token counts. Returns None if not applicable."""
        return None
