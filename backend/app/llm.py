"""AzureChatOpenAI singleton factory."""
from functools import lru_cache

from langchain_openai import AzureChatOpenAI

from app.config import get_settings


@lru_cache
def get_llm(streaming: bool = False) -> AzureChatOpenAI:
    """Return a cached AzureChatOpenAI instance.

    streaming=True and streaming=False are cached as separate singletons.
    max_retries=3 uses LangChain's built-in exponential backoff for 429 errors.
    """
    s = get_settings()
    return AzureChatOpenAI(
        azure_endpoint=s.azure_openai_endpoint,
        azure_deployment=s.azure_openai_deployment_name,
        openai_api_version=s.azure_openai_api_version,
        openai_api_key=s.azure_openai_api_key,
        streaming=streaming,
        temperature=0,
        max_retries=3,
    )
