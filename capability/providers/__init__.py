"""Provider factory for capability benchmark."""

from capability.providers.base import Provider


def get_provider(name: str, model: str, **kwargs) -> Provider:
    """Create a provider instance by name.

    Args:
        name: Provider name ("anthropic" or "ollama").
        model: Model identifier (e.g. "claude-sonnet-4-5" or "qwen2.5:14b").
        **kwargs: Extra arguments passed to the provider constructor.
    """
    if name == "anthropic":
        from capability.providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(model=model, **kwargs)
    elif name == "ollama":
        from capability.providers.ollama_provider import OllamaProvider
        return OllamaProvider(model=model, **kwargs)
    else:
        raise ValueError(f"Unknown provider: {name!r}. Supported: anthropic, ollama")
