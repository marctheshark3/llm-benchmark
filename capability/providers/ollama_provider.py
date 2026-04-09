"""Ollama API provider implementation using /api/chat for tool-calling support."""

import json
import time

import requests

from capability.providers.base import (
    Provider, CompletionResult, Message, TextBlock, ToolSpec,
)
from capability.providers.schema_adapter import (
    toolspec_to_ollama, ollama_tool_calls_to_canonical, canonical_messages_to_ollama,
)
from capability.config import OLLAMA_BASE

# Models known to support tool calling
_TOOL_CAPABLE_PREFIXES = [
    "qwen2.5", "qwen3", "llama3.1", "llama3.2", "llama3.3",
    "mistral-nemo", "mistral", "mixtral",
    "command-r", "firefunction",
]


class OllamaProvider(Provider):
    """Provider for local Ollama models via /api/chat."""

    name = "ollama"
    supports_tools = True

    def __init__(self, model: str, base_url: str | None = None, **kwargs):
        self.model = model
        self._base = base_url or OLLAMA_BASE
        self._turn_counter = 0
        # Verify connectivity
        try:
            resp = requests.get(f"{self._base}/api/tags", timeout=5)
            resp.raise_for_status()
        except requests.RequestException as e:
            raise ConnectionError(
                f"Cannot connect to Ollama at {self._base}. "
                f"Ensure Ollama is running (ollama serve): {e}"
            )
        # Warn if model may not support tools
        model_lower = model.lower()
        if not any(model_lower.startswith(p) for p in _TOOL_CAPABLE_PREFIXES):
            from capability.logging_util import log_warn
            log_warn(
                f"Model {model!r} may not support tool calling. "
                f"Known tool-capable prefixes: {', '.join(_TOOL_CAPABLE_PREFIXES)}"
            )

    def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        stop_sequences: list[str] | None = None,
    ) -> CompletionResult:
        ollama_messages = canonical_messages_to_ollama(messages)

        if system:
            ollama_messages.insert(0, {"role": "system", "content": system})

        payload = {
            "model": self.model,
            "messages": ollama_messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if tools:
            payload["tools"] = [toolspec_to_ollama(t) for t in tools]
        if stop_sequences:
            payload["options"]["stop"] = stop_sequences

        start = time.perf_counter()
        resp = requests.post(
            f"{self._base}/api/chat",
            json=payload,
            timeout=300,
        )
        resp.raise_for_status()
        latency_ms = (time.perf_counter() - start) * 1000

        data = resp.json()
        msg_data = data.get("message", {})

        # Build canonical blocks
        blocks = []
        content_text = msg_data.get("content", "")
        if content_text:
            blocks.append(TextBlock(text=content_text))

        tool_calls_raw = msg_data.get("tool_calls", [])
        if tool_calls_raw:
            tool_blocks = ollama_tool_calls_to_canonical(tool_calls_raw, turn=self._turn_counter)
            blocks.extend(tool_blocks)

        self._turn_counter += 1

        # Determine stop reason
        if tool_calls_raw:
            stop_reason = "tool_use"
        elif data.get("done_reason") == "length":
            stop_reason = "max_tokens"
        else:
            stop_reason = "end_turn"

        # Token counts from Ollama response
        input_tokens = data.get("prompt_eval_count", 0) or 0
        output_tokens = data.get("eval_count", 0) or 0

        return CompletionResult(
            message=Message(role="assistant", content=blocks),
            stop_reason=stop_reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            raw=data,
            latency_ms=latency_ms,
            cost_usd=None,
        )

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float | None:
        return None  # Local inference, no API cost
