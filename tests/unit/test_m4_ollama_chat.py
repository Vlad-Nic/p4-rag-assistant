"""Exercise provider configuration and error handling with a mocked ChatOllama."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.core.config import LLM_OUTPUT_TOKENS, Settings
from app.integrations.ollama_chat import OllamaChatModel
from app.services.rag import ModelUnavailable


class OllamaChatTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = Settings(
            _env_file=None,
            llm_model="llama3.2:3b",
            ollama_base_url="http://localhost:11434",
            llm_num_ctx=4096,
        )
        patcher = patch("app.integrations.ollama_chat.ChatOllama")
        self.factory = patcher.start()
        self.addCleanup(patcher.stop)
        self.chat = self.factory.return_value
        self.chat.ainvoke = AsyncMock()
        self.model = OllamaChatModel(self.settings)

    async def test_settings_and_messages_used(self):
        self.factory.assert_called_once_with(
            model=self.settings.llm_model,
            base_url=self.settings.ollama_base_url,
            temperature=0,
            num_ctx=4096,
            num_predict=LLM_OUTPUT_TOKENS,
        )
        self.chat.ainvoke.return_value = SimpleNamespace(content=" Answer ")
        result = await self.model.generate(system="Policy", user="Question")
        self.assertEqual(result, "Answer")
        self.chat.ainvoke.assert_awaited_once_with([("system", "Policy"), ("human", "Question")])

    async def test_provider_failure_is_sanitized(self):
        self.chat.ainvoke.side_effect = RuntimeError("sensitive provider data")
        with self.assertLogs("app.integrations.ollama_chat", level="WARNING") as logs:
            with self.assertRaises(ModelUnavailable) as error:
                await self.model.generate(system="Policy", user="Question")
        self.assertNotIn("sensitive", str(error.exception))
        self.assertIn("error_type=RuntimeError", logs.output[0])
        self.assertNotIn("sensitive", logs.output[0])
        self.assertIsNone(logs.records[0].exc_info)

    async def test_http_status_logged_without_provider_text(self):
        class MissingModelError(Exception):
            status_code = 404

        self.chat.ainvoke.side_effect = MissingModelError("sensitive model error")
        with self.assertLogs("app.integrations.ollama_chat", level="WARNING") as logs:
            with self.assertRaises(ModelUnavailable):
                await self.model.generate(system="Policy", user="Question")
        self.assertIn("error_type=MissingModelError status_code=404", logs.output[0])
        self.assertNotIn("sensitive", logs.output[0])

    async def test_oversized_prompt_rejected_before_provider_call(self):
        with self.assertRaisesRegex(ValueError, "context budget"):
            await self.model.generate(system="Policy", user="x" * 4096)
        self.chat.ainvoke.assert_not_awaited()

    async def test_non_text_or_blank_response_rejected(self):
        for content in ("", " ", [], [{"type": "text", "text": "Answer"}]):
            with self.subTest(content=content), self.assertRaises(ModelUnavailable):
                self.chat.ainvoke.return_value = SimpleNamespace(content=content)
                await self.model.generate(system="Policy", user="Question")
