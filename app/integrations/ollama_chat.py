"""LangChain Ollama provider; no credentials or prompts are logged here."""

import asyncio
import logging

from langchain_ollama import ChatOllama

from app.core.config import LLM_OUTPUT_TOKENS, Settings
from app.services.rag import ModelUnavailable
from app.services.rag_context import fits_prompt

log = logging.getLogger(__name__)


class OllamaChatModel:
    def __init__(self, settings: Settings) -> None:
        self._num_ctx = settings.llm_num_ctx
        self._chat = ChatOllama(
            model=settings.llm_model,
            base_url=settings.ollama_base_url,
            temperature=0,
            num_ctx=self._num_ctx,
            num_predict=LLM_OUTPUT_TOKENS,
        )

    async def generate(self, *, system: str, user: str) -> str:
        if not fits_prompt(system=system, user=user, num_ctx=self._num_ctx):
            raise ValueError("Prompt exceeds the configured context budget")
        try:
            async with asyncio.timeout(60):
                response = await self._chat.ainvoke([("system", system), ("human", user)])
        except Exception as error:
            # An HTTP status and the exception class are safe diagnostics.
            # Never log the exception text, response body, traceback or prompt.
            status = getattr(error, "status_code", None)
            log.warning(
                "Ollama request failed: error_type=%s status_code=%s",
                type(error).__name__,
                status if isinstance(status, int) else None,
            )
            raise ModelUnavailable("The local language model is unavailable") from None
        content = response.content
        if not isinstance(content, str) or not content.strip():
            raise ModelUnavailable("The local language model returned no text")
        return content.strip()
