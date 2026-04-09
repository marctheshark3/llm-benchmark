"""Convert between canonical types and provider-specific wire formats."""

from capability.providers.base import (
    ToolSpec, TextBlock, ToolUseBlock, ToolResultBlock, Message,
)


# --- Anthropic conversions ---

def toolspec_to_anthropic(spec: ToolSpec) -> dict:
    """Convert a ToolSpec to the Anthropic API tool format."""
    return {
        "name": spec.name,
        "description": spec.description,
        "input_schema": spec.input_schema,
    }


def anthropic_blocks_to_canonical(content_blocks: list[dict]) -> list:
    """Convert Anthropic response content blocks to canonical Block list."""
    result = []
    for block in content_blocks:
        if block.get("type") == "text":
            result.append(TextBlock(text=block.get("text", "")))
        elif block.get("type") == "tool_use":
            result.append(ToolUseBlock(
                id=block.get("id", ""),
                name=block.get("name", ""),
                input=block.get("input", {}),
            ))
    return result


def tool_results_to_anthropic(results: list[ToolResultBlock]) -> list[dict]:
    """Convert ToolResultBlocks to Anthropic user-message content."""
    return [
        {
            "type": "tool_result",
            "tool_use_id": r.tool_use_id,
            "content": r.content,
            **({"is_error": True} if r.is_error else {}),
        }
        for r in results
    ]


def canonical_messages_to_anthropic(messages: list[Message]) -> list[dict]:
    """Convert canonical Message list to Anthropic messages format."""
    result = []
    for msg in messages:
        content = []
        for block in msg.content:
            if isinstance(block, TextBlock):
                content.append({"type": "text", "text": block.text})
            elif isinstance(block, ToolUseBlock):
                content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
            elif isinstance(block, ToolResultBlock):
                entry = {
                    "type": "tool_result",
                    "tool_use_id": block.tool_use_id,
                    "content": block.content,
                }
                if block.is_error:
                    entry["is_error"] = True
                content.append(entry)
            elif isinstance(block, str):
                content.append({"type": "text", "text": block})
        result.append({"role": msg.role, "content": content})
    return result


# --- Ollama conversions ---

def toolspec_to_ollama(spec: ToolSpec) -> dict:
    """Convert a ToolSpec to the Ollama tool format."""
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.input_schema,
        },
    }


def ollama_tool_calls_to_canonical(tool_calls: list[dict], turn: int = 0) -> list[ToolUseBlock]:
    """Convert Ollama tool_calls to canonical ToolUseBlocks.

    Ollama doesn't generate tool call IDs, so we synthesize them
    deterministically as `call_{turn}_{i}`.
    """
    result = []
    for i, tc in enumerate(tool_calls):
        func = tc.get("function", {})
        result.append(ToolUseBlock(
            id=f"call_{turn}_{i}",
            name=func.get("name", ""),
            input=func.get("arguments", {}),
        ))
    return result


def canonical_messages_to_ollama(messages: list[Message]) -> list[dict]:
    """Convert canonical Message list to Ollama chat messages format."""
    import json
    result = []
    for msg in messages:
        if msg.role == "assistant":
            text_parts = []
            tool_calls = []
            for block in msg.content:
                if isinstance(block, TextBlock):
                    text_parts.append(block.text)
                elif isinstance(block, ToolUseBlock):
                    tool_calls.append({
                        "function": {
                            "name": block.name,
                            "arguments": block.input,
                        }
                    })
            entry = {"role": "assistant", "content": "\n".join(text_parts)}
            if tool_calls:
                entry["tool_calls"] = tool_calls
            result.append(entry)
        elif msg.role == "user":
            # Check if content has tool results
            tool_results = [b for b in msg.content if isinstance(b, ToolResultBlock)]
            if tool_results:
                # Ollama uses role="tool" for each tool result
                for tr in tool_results:
                    result.append({
                        "role": "tool",
                        "content": tr.content if isinstance(tr.content, str) else json.dumps(tr.content),
                    })
            else:
                text = " ".join(
                    b.text if isinstance(b, TextBlock) else str(b)
                    for b in msg.content
                    if isinstance(b, (TextBlock, str))
                )
                result.append({"role": "user", "content": text})
        elif msg.role == "system":
            text = " ".join(
                b.text if isinstance(b, TextBlock) else str(b)
                for b in msg.content
                if isinstance(b, (TextBlock, str))
            )
            result.append({"role": "system", "content": text})
    return result
