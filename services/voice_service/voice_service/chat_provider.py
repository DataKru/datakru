"""Thin OpenAI-compatible chat client. Default provider is Sarvam."""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

import httpx

from voice_service import sarvam

logger = logging.getLogger(__name__)


class ChatProviderError(RuntimeError):
    """Raised when the configured chat provider fails."""


def provider_name() -> str:
    explicit = (os.getenv("BRAIN_PROVIDER") or "").strip().lower()
    if explicit:
        return explicit
    mode = (os.getenv("VOICE_BRAIN", "off") or "off").strip().lower()
    if mode in ("openai", "openai_compat", "compat"):
        return "openai_compat"
    if mode in ("ollama",):
        return "ollama"
    if mode in ("1", "true", "on", "sarvam", "llm"):
        return "sarvam"
    return "none"


def _compat_key() -> Optional[str]:
    return os.getenv("BRAIN_API_KEY") or os.getenv("OPENAI_API_KEY") or None


def provider_configured(name: Optional[str] = None) -> bool:
    chosen = name or provider_name()
    if chosen in ("sarvam",):
        return sarvam.is_configured()
    if chosen in ("openai_compat", "openai", "compat", "ollama"):
        return bool(_compat_key() or os.getenv("BRAIN_BASE_URL"))
    return False


def default_model(name: Optional[str] = None) -> str:
    chosen = name or provider_name()
    env_model = os.getenv("BRAIN_MODEL") or os.getenv("SARVAM_CHAT_MODEL")
    if env_model:
        return env_model
    if chosen in ("openai_compat", "openai", "compat"):
        return "gpt-4o-mini"
    if chosen == "ollama":
        return "llama3.1"
    return os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b")


def complete_chat(
    *,
    messages: list[dict[str, Any]],
    tools: Optional[list[dict[str, Any]]] = None,
    tool_choice: Optional[str | dict[str, Any]] = "auto",
    temperature: float = 0.2,
    max_tokens: int = 512,
) -> dict[str, Any]:
    """Return an OpenAI-shaped chat.completions payload."""
    name = provider_name()
    if name in ("none", "off", "rules"):
        raise ChatProviderError("chat provider is disabled")
    if name in ("sarvam",) or (name not in ("openai_compat", "openai", "compat", "ollama") and sarvam.is_configured()):
        try:
            return sarvam.chat_completions(
                messages=messages,
                model=default_model("sarvam"),
                tools=tools,
                tool_choice=tool_choice,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort=os.getenv("SARVAM_CHAT_REASONING_EFFORT", "low"),
            )
        except sarvam.SarvamError as exc:
            raise ChatProviderError(str(exc)) from exc
    return _openai_compat_chat(
        messages=messages,
        tools=tools,
        tool_choice=tool_choice,
        temperature=temperature,
        max_tokens=max_tokens,
        name=name,
    )


def _openai_compat_chat(
    *,
    messages: list[dict[str, Any]],
    tools: Optional[list[dict[str, Any]]],
    tool_choice: Optional[str | dict[str, Any]],
    temperature: float,
    max_tokens: int,
    name: str,
) -> dict[str, Any]:
    base = (os.getenv("BRAIN_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    if name == "ollama" and "BRAIN_BASE_URL" not in os.environ:
        base = "http://127.0.0.1:11434/v1"
    key = _compat_key()
    url = f"{base}/chat/completions"
    body: dict[str, Any] = {
        "model": default_model(name),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if tools:
        body["tools"] = tools
    if tool_choice is not None:
        body["tool_choice"] = tool_choice
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    timeout = float(os.getenv("BRAIN_TIMEOUT_SECONDS", os.getenv("SARVAM_CHAT_TIMEOUT_SECONDS", "45")))
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=body)
            if response.status_code >= 400:
                detail = response.text[:500]
                logger.warning("chat provider HTTP %s: %s", response.status_code, detail)
                raise ChatProviderError(f"chat request failed ({response.status_code}): {detail}")
            return response.json()
    except httpx.HTTPError as exc:
        raise ChatProviderError(f"chat request failed: {exc}") from exc
