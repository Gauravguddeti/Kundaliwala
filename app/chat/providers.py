"""Swappable free-tier LLM providers (server-side only; API keys from .env)."""
from __future__ import annotations

import os
from typing import Any
import httpx
from dotenv import load_dotenv

from app.engine.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)


class ProviderError(RuntimeError):
    """Raised when an LLM provider is unavailable, rate-limited, or errors."""


def _get_env_any(*names: str) -> str | None:
    for n in names:
        v = os.getenv(n)
        if v and v.strip():
            return v.strip()
    return None


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else _get_env_any("GEMINI_API_KEY", "gemini_api")
        self.model = model or _get_env_any("GEMINI_MODEL") or "gemini-2.5-flash"

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise ProviderError("Gemini API key not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600},
        }
        try:
            r = httpx.post(url, params={"key": self.api_key}, json=payload, timeout=25.0)
        except Exception as exc:
            raise ProviderError(f"Gemini network error: {exc}") from exc
        if r.status_code != 200:
            raise ProviderError(f"Gemini HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        try:
            return str(data["candidates"][0]["content"]["parts"][0]["text"]).strip()
        except (KeyError, IndexError) as exc:
            raise ProviderError(f"Unexpected Gemini response format: {exc}") from exc


class GroqProvider:
    name = "groq"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else _get_env_any("GROQ_API_KEY", "groq_api")
        self.model = model or _get_env_any("GROQ_MODEL") or "openai/gpt-oss-20b"

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise ProviderError("Groq API key not configured")
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 600,
        }
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=25.0)
        except Exception as exc:
            raise ProviderError(f"Groq network error: {exc}") from exc
        if r.status_code != 200:
            raise ProviderError(f"Groq HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        try:
            return str(data["choices"][0]["message"]["content"]).strip()
        except (KeyError, IndexError) as exc:
            raise ProviderError(f"Unexpected Groq response format: {exc}") from exc


def get_configured_providers() -> list[Any]:
    """Return available providers in priority order: Gemini primary, Groq fallback."""
    providers = []
    g = GeminiProvider()
    if g.available():
        providers.append(g)
    q = GroqProvider()
    if q.available():
        providers.append(q)
    return providers
