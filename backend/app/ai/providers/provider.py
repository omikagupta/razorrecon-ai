from abc import ABC, abstractmethod
import json
import os
import re
from pathlib import Path

import anyio
import httpx

from dotenv import load_dotenv


# Load environment variables from project root .env
PROJECT_ROOT = Path(__file__).resolve().parents[4]
ENV_PATH = PROJECT_ROOT / ".env"

load_dotenv(ENV_PATH)


class AIProvider(ABC):
    """
    Abstract interface for AI providers.

    This abstraction allows RazorRecon AI to support different
    LLM providers without coupling investigation logic to one vendor.
    """

    @abstractmethod
    def generate(
        self,
        prompt: str,
    ) -> str:
        """
        Generate a response from the configured AI provider.
        """


class DisabledAIProvider(AIProvider):
    """
    Provider used when AI is intentionally disabled.
    """

    def generate(
        self,
        prompt: str,
    ) -> str:
        raise RuntimeError(
            "AI provider is disabled. "
            "Configure LLM_PROVIDER to enable AI investigation."
        )


class BoundedGeminiProvider(AIProvider):
    """Single non-streaming Gemini generation with a hard client deadline."""

    name = "gemini"
    MAX_PROMPT_BYTES = 4500
    MAX_OUTPUT_TOKENS = 600

    def __init__(self, key: str, model: str):
        if not key or not re.fullmatch(r"gemini-[a-z0-9.\-]{1,60}", model):
            raise RuntimeError("External provider configuration is unavailable.")
        self.key, self.model = key, model

    def generate(self, prompt: str) -> str:
        return self.complete(prompt)[0]

    def complete(self, prompt: str) -> tuple[str, dict]:
        if not prompt.isascii() or len(prompt) > self.MAX_PROMPT_BYTES:
            raise ValueError("Provider input exceeds its size budget.")
        try:
            return anyio.run(self._request, prompt)
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderFailure("TIMEOUT") from None
        except httpx.HTTPError:
            raise ProviderFailure("UNAVAILABLE") from None
        except (KeyError, IndexError, TypeError, ValueError, RecursionError):
            raise ProviderFailure("INVALID_RESPONSE") from None

    async def _request(self, prompt):
        data = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json", "maxOutputTokens": self.MAX_OUTPUT_TOKENS, "candidateCount": 1,
                "thinkingConfig": {"thinkingBudget": 0},
            },
        }
        with anyio.fail_after(8):
            async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
                async with client.stream(
                    "POST", f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                    headers={"x-goog-api-key": self.key}, json=data,
                ) as response:
                    if response.status_code == 429:
                        raise ProviderFailure("RATE_LIMITED")
                    response.raise_for_status()
                    raw = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(raw) + len(chunk) > 16_384:
                            raise ProviderFailure("INVALID_RESPONSE")
                        raw.extend(chunk)
                    envelope = json.loads(raw)
        candidate = envelope["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ProviderFailure("INVALID_RESPONSE")
        text = "".join(part["text"] for part in candidate["content"]["parts"] if not part.get("thought"))
        usage = envelope.get("usageMetadata") or {}
        return text, {key: usage[key] for key in ("promptTokenCount", "candidatesTokenCount", "totalTokenCount")
                      if type(usage.get(key)) is int and 0 <= usage[key] <= 10000}


class ProviderFailure(RuntimeError):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


class GeminiProvider(AIProvider):
    """
    Gemini API provider implementation.
    """

    def __init__(self) -> None:
        try:
            from google import genai
        except ImportError as error:
            raise RuntimeError(
                "Google GenAI SDK is not installed. "
                "Install it using: pip install -U google-genai"
            ) from error

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY environment variable is not configured."
            )

        self.model = os.getenv(
            "LLM_MODEL",
            "gemini-2.5-flash",
        )

        self.client = genai.Client(
            api_key=api_key,
        )

    def generate(
        self,
        prompt: str,
    ) -> str:
        """
        Generate a response using Gemini.
        """

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
            )
        except Exception as error:
            raise RuntimeError(
                f"Gemini generation failed: {str(error)}"
            ) from error

        if not response.text:
            raise RuntimeError(
                "Gemini returned an empty response."
            )

        return response.text


def get_ai_provider() -> AIProvider:
    """
    Return the configured AI provider.

    Supported providers:
    - none
    - gemini
    """

    provider_name = os.getenv(
        "LLM_PROVIDER",
        "none",
    ).strip().lower()

    if provider_name in {"", "none", "disabled"}:
        return DisabledAIProvider()

    if provider_name == "gemini":
        return GeminiProvider()

    raise RuntimeError(
        f"Unsupported AI provider: {provider_name}"
    )
