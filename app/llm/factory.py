"""
factory.py — Build the Active LLM Provider from Configuration
================================================================
Provider/model/generation params come from config.py; the API key
from .env. To add a provider: implement AbstractLLMProvider in
providers.py and register it in `_PROVIDERS` — nothing else changes.
"""

from __future__ import annotations

from app.config import Settings
from app.llm.base import AbstractLLMProvider, LLMGenerationConfig
from app.llm.providers import AnthropicProvider, GeminiProvider, GroqProvider, OpenAIProvider

_PROVIDERS: dict[str, type[AbstractLLMProvider]] = {
    "groq": GroqProvider,
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "gemini": GeminiProvider,
}


def create_llm_provider(
    provider_name: str,
    api_key: str,
    model: str,
    gen: LLMGenerationConfig,
) -> AbstractLLMProvider:
    """Instantiate a provider by registry name."""
    provider_cls = _PROVIDERS.get(provider_name)
    if provider_cls is None:
        raise ValueError(
            f"Unknown LLM provider '{provider_name}'. "
            f"Available providers: {', '.join(_PROVIDERS)}"
        )
    return provider_cls(api_key=api_key, model=model, gen=gen)


def build_llm_provider(settings: Settings) -> AbstractLLMProvider:
    """Build the provider selected in `settings.llm.provider`."""
    provider_name = settings.llm.provider
    api_key = settings.llm_api_key(provider_name)
    if not api_key:
        raise ValueError(
            f"LLM provider is '{provider_name}' but {provider_name.upper()}_API_KEY "
            f"is not set. Add it to backend/.env."
        )

    return create_llm_provider(
        provider_name=provider_name,
        api_key=api_key,
        model=settings.llm_model(provider_name),
        gen=LLMGenerationConfig(
            temperature=settings.llm.temperature,
            max_tokens=settings.llm.max_tokens,
            timeout_seconds=settings.llm.request_timeout_seconds,
            max_retries=settings.llm.max_retries,
        ),
    )
