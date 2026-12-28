"""Optional JSON chat adapter. No credentials or network access in mock mode."""

import json
import os
from hashlib import sha256
from urllib.parse import urlsplit

import httpx

from .controls import MAX_OUTPUT
from .models import Company, Finding
from .provider import MockProvider, Provider, extraction_prompt, judge_prompt
from .validation import InvalidOutput


class ChatProvider:
    def __init__(self, url: str, model: str, key: str, micros_per_token: int):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError("LEAD_CHAT_URL must be an HTTPS chat completions endpoint")
        if not model or not key or micros_per_token <= 0:
            raise ValueError("Set a model, API key and positive token price ceiling")
        self.url, self.model, self._key = url, model, key
        self.micros_per_token = micros_per_token

    def _complete(self, prompt: str) -> str:
        response = httpx.post(
            self.url,
            headers={"Authorization": f"Bearer {self._key}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "max_tokens": MAX_OUTPUT,
                "temperature": 0,
            },
            timeout=15,
        )
        response.raise_for_status()
        try:
            raw = response.json()["choices"][0]["message"]["content"]
            if not isinstance(raw, str):
                raise TypeError
            return raw
        except (ValueError, IndexError, KeyError, TypeError):
            raise InvalidOutput("provider_envelope_invalid") from None

    def extract(self, target: Company) -> str:
        return self._complete(extraction_prompt(target))

    def judge(self, target: Company, finding: Finding) -> str:
        return self._complete(judge_prompt(target, finding))


def provider_fingerprint(provider: Provider, rate: int) -> str:
    """Bind retries to the same backend and price without retaining credentials."""
    if isinstance(provider, ChatProvider):
        identity = ("chat", urlsplit(provider.url).netloc, provider.model)
    elif isinstance(provider, MockProvider):
        identity = ("mock",)
    else:
        identity = ("custom", type(provider).__module__, type(provider).__qualname__)
    return sha256(json.dumps((identity, rate)).encode()).hexdigest()


def configured_provider() -> Provider:
    mode = os.getenv("LEAD_PROVIDER", "mock")
    if mode == "mock":
        return MockProvider()
    if mode != "chat":
        raise ValueError("LEAD_PROVIDER must be mock or chat")
    try:
        return ChatProvider(
            os.environ["LEAD_CHAT_URL"], os.environ["LEAD_MODEL"],
            os.environ["LEAD_API_KEY"], int(os.environ["LEAD_MICROS_PER_TOKEN"]),
        )
    except KeyError as exc:
        raise ValueError(f"Missing {exc.args[0]} for chat mode") from None
