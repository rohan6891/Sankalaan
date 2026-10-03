"""
providers.py — Concrete LLM Providers
========================================
One small adapter per vendor. Vendor SDKs are imported lazily so only
the active provider's package has to be importable.
"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from app.llm.base import AbstractLLMProvider, LLMGenerationConfig


class _LangChainProvider(AbstractLLMProvider):
    """Shared plumbing: holds the built chat model and its identity."""

    provider_name: str = ""

    def __init__(self, model: str, chat_model: BaseChatModel) -> None:
        self._model_name = model
        self._chat_model = chat_model

    def get_chat_model(self) -> BaseChatModel:
        return self._chat_model

    def get_provider_name(self) -> str:
        return self.provider_name

    def get_model_name(self) -> str:
        return self._model_name


class GroqProvider(_LangChainProvider):
    """Groq Cloud (Llama, GPT-OSS, ...) via langchain-groq."""

    provider_name = "Groq"

    def __init__(self, api_key: str, model: str, gen: LLMGenerationConfig) -> None:
        from langchain_groq import ChatGroq

        super().__init__(model, ChatGroq(
            api_key=api_key,
            model=model,
            temperature=gen.temperature,
            max_tokens=gen.max_tokens,
            timeout=gen.timeout_seconds,
            max_retries=gen.max_retries,
        ))


class OpenAIProvider(_LangChainProvider):
    """OpenAI (GPT family) via langchain-openai."""

    provider_name = "OpenAI"

    def __init__(self, api_key: str, model: str, gen: LLMGenerationConfig) -> None:
        from langchain_openai import ChatOpenAI

        super().__init__(model, ChatOpenAI(
            api_key=api_key,
            model=model,
            temperature=gen.temperature,
            max_tokens=gen.max_tokens,
            timeout=gen.timeout_seconds,
            max_retries=gen.max_retries,
        ))


class AnthropicProvider(_LangChainProvider):
    """Anthropic (Claude) via langchain-anthropic."""

    provider_name = "Anthropic"

    def __init__(self, api_key: str, model: str, gen: LLMGenerationConfig) -> None:
        from langchain_anthropic import ChatAnthropic

        super().__init__(model, ChatAnthropic(
            api_key=api_key,
            model=model,
            temperature=gen.temperature,
            max_tokens=gen.max_tokens,
            timeout=gen.timeout_seconds,
            max_retries=gen.max_retries,
        ))


class GeminiProvider(_LangChainProvider):
    """Google Gemini via langchain-google-genai."""

    provider_name = "Google Gemini"

    def __init__(self, api_key: str, model: str, gen: LLMGenerationConfig) -> None:
        from langchain_google_genai import ChatGoogleGenerativeAI

        super().__init__(model, ChatGoogleGenerativeAI(
            google_api_key=api_key,
            model=model,
            temperature=gen.temperature,
            max_output_tokens=gen.max_tokens,
            timeout=gen.timeout_seconds,
            max_retries=gen.max_retries,
        ))
