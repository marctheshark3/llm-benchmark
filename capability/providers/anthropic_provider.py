"""Anthropic API provider implementation."""

import time

from capability.providers.base import (
    Provider, CompletionResult, Message, TextBlock, ToolSpec,
)
from capability.providers.schema_adapter import (
    toolspec_to_anthropic, anthropic_blocks_to_canonical, canonical_messages_to_anthropic,
)
from capability.config import ANTHROPIC_API_KEY

# Pricing per 1M tokens (input, output) — last updated 2025-05
_PRICING = {
    "claude-sonnet-4-5": (3.0, 15.0),
    "claude-sonnet-4-5-20250514": (3.0, 15.0),
    "claude-haiku-3-5": (0.80, 4.0),
    "claude-haiku-3-5-20241022": (0.80, 4.0),
    "claude-opus-4-0": (15.0, 75.0),
    "claude-opus-4-0-20250514": (15.0, 75.0),
}


class AnthropicProvider(Provider):
    """Provider for Anthropic Claude models."""

    name = "anthropic"
    supports_tools = True

    def __init__(self, model: str, api_key: str | None = None, **kwargs):
        try:
            import anthropic
        except ImportError:
            raise ImportError(
                "The 'anthropic' package is required for the Anthropic provider. "
                "Install it with: pip install anthropic"
            )
        self.model = model
        key = api_key or ANTHROPIC_API_KEY
        if not key:
            raise ValueError(
                "Anthropic API key required. Set ANTHROPIC_API_KEY environment variable "
                "or pass api_key= to the provider."
            )
        self._client = anthropic.Anthropic(api_key=key)

    def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        stop_sequences: list[str] | None = None,
    ) -> CompletionResult:
        kwargs = {
            "model": self.model,
            "messages": canonical_messages_to_anthropic(messages),
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = [toolspec_to_anthropic(t) for t in tools]
        if stop_sequences:
            kwargs["stop_sequences"] = stop_sequences

        start = time.perf_counter()
        response = self._client.messages.create(**kwargs)
        latency_ms = (time.perf_counter() - start) * 1000

        canonical_blocks = anthropic_blocks_to_canonical(
            [b.model_dump() if hasattr(b, "model_dump") else b.__dict__ for b in response.content]
        )

        stop_reason = response.stop_reason
        if stop_reason == "end_turn":
            pass
        elif stop_reason == "tool_use":
            pass
        elif stop_reason == "max_tokens":
            pass
        else:
            stop_reason = "end_turn"

        return CompletionResult(
            message=Message(role="assistant", content=canonical_blocks),
            stop_reason=stop_reason,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            raw=response.model_dump() if hasattr(response, "model_dump") else {},
            latency_ms=latency_ms,
            cost_usd=self.estimate_cost(response.usage.input_tokens, response.usage.output_tokens),
        )

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float | None:
        pricing = _PRICING.get(self.model)
        if not pricing:
            # Try partial match
            for key, val in _PRICING.items():
                if key in self.model or self.model in key:
                    pricing = val
                    break
        if pricing:
            in_cost, out_cost = pricing
            return (input_tokens * in_cost + output_tokens * out_cost) / 1_000_000
        return None
