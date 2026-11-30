"""LLM provider factory — built purely from configuration."""

import pytest

from app.llm import LLMGenerationConfig, build_llm_provider
from app.llm.factory import create_llm_provider
from app.llm.providers import GroqProvider


def test_requires_api_key_of_active_provider(make_settings):
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        build_llm_provider(make_settings())


def test_uses_configured_model_and_generation_params(make_settings):
    s = make_settings(
        GROQ_API_KEY="gsk-test",
        LLM__MODELS__GROQ="llama-test",
        LLM__TEMPERATURE="0.3",
        LLM__MAX_TOKENS="1234",
    )
    provider = build_llm_provider(s)
    assert isinstance(provider, GroqProvider)
    assert provider.describe() == "Groq (llama-test)"
    chat = provider.get_chat_model()
    assert chat.temperature == 0.3
    assert chat.max_tokens == 1234


def test_unknown_provider_rejected():
    gen = LLMGenerationConfig(temperature=0, max_tokens=1, timeout_seconds=1, max_retries=0)
    with pytest.raises(ValueError, match="Unknown LLM provider"):
        create_llm_provider("nope", "key", "model", gen)
