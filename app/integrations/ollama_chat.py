"""LangChain Ollama provider; no credentials or prompts are logged here."""

import asyncio

from langchain_ollama import ChatOllama

from app.core.config import Settings
from app.services.rag import ModelUnavailable


class OllamaChatModel:
    def __init__(self, settings: Settings) -> None:
        self._chat = ChatOllama(
            model=settings.llm_model,
            base_url=settings.ollama_base_url,
            temperature=0,
        )

    async def generate(self, *, system: str, user: str) -> str:
        try:
            async with asyncio.timeout(60):
                response = await self._chat.ainvoke([("system", system), ("human", user)])
        except Exception:
            # Avoid exposing provider error bodies (which can contain prompt data).
            raise ModelUnavailable("The local language model is unavailable") from None
        content = response.content
        if not isinstance(content, str) or not content.strip():
            raise ModelUnavailable("The local language model returned no text")
        return content.strip()
