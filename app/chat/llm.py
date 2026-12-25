from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.config import settings


class LLMConfigError(Exception):
    """The chat model is not configured (missing key, unknown provider)."""


def get_llm() -> BaseChatModel:
    """One LangChain factory for every chat provider: init_chat_model(model, model_provider=...).

    Ollama runs locally and needs no key; online providers (groq, openai, anthropic ...) need LLM_API_KEY.
    Another provider = `uv add langchain-<provider>` and LLM_PROVIDER=<provider>.
    """
    provider = settings.llm_provider.lower()
    kwargs: dict = {"temperature": settings.llm_temperature}

    if provider == "ollama":
        kwargs["base_url"] = settings.ollama_host
    else:
        if not settings.llm_api_key:
            raise LLMConfigError(f"LLM_API_KEY is not set (the '{provider}' provider needs one)")
        kwargs.update(api_key=settings.llm_api_key, timeout=settings.llm_timeout_seconds, max_retries=2)
        if settings.llm_base_url:
            kwargs["base_url"] = settings.llm_base_url

    try:
        return init_chat_model(settings.llm_model, model_provider=provider, **kwargs)
    except ImportError as e:  # the provider's langchain-<provider> package is not installed
        raise LLMConfigError(f"Provider '{provider}' needs its LangChain package (uv add langchain-{provider}): {e}") from e
    except ValueError as e:  # unknown provider name
        raise LLMConfigError(f"Cannot use LLM_PROVIDER '{settings.llm_provider}': {e}") from e
