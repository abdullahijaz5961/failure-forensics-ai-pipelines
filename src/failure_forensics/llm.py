from __future__ import annotations

import json
import re
import time
import httpx
from .settings import Settings


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def complete(self, prompt: str) -> tuple[str, int, int]:
        if self.settings.llm_provider == "mock":
            return self._mock(prompt), estimate_tokens(prompt), estimate_tokens(prompt) // 3
        if self.settings.llm_provider != "openai":
            raise ValueError(f"Unsupported LLM_PROVIDER: {self.settings.llm_provider}")
        if not self.settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is required")
        async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json={
                    "model": self.settings.openai_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
            )
            response.raise_for_status()
            data = response.json()
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return text, int(usage.get("prompt_tokens", estimate_tokens(prompt))), int(usage.get("completion_tokens", estimate_tokens(text)))

    @staticmethod
    def _mock(prompt: str) -> str:
        # The pipeline performs deterministic local processing. This method exists so every span
        # still records a provider-compatible raw response.
        return json.dumps({"acknowledged": True, "confidence": 4, "prompt_excerpt": prompt[:100]})
