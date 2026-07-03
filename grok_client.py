"""xAI Grok API client for My English Notebook."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from openai import OpenAI, PermissionDeniedError

DEFAULT_MODEL = os.environ.get("GROK_MODEL", "grok-4.3")
DEFAULT_TIMEOUT = float(os.environ.get("GROK_TIMEOUT", "120"))
AUTH_FILE = Path(os.environ.get("GROK_AUTH_FILE", Path.home() / ".grok" / "auth.json"))


class GrokConfigError(RuntimeError):
    pass


class GrokCreditsError(GrokConfigError):
    pass


def _parse_expiry(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def load_oauth_token() -> tuple[str, str]:
    if not AUTH_FILE.exists():
        raise GrokConfigError(
            f"找不到 Grok 登入檔 {AUTH_FILE}。請先在 Grok CLI / Cursor 用 hungyil@supermicro.com 登入。"
        )
    data = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
    if not data:
        raise GrokConfigError("Grok 登入檔是空的，請重新登入 Grok CLI。")
    entry = next(iter(data.values()))
    token = (entry.get("key") or "").strip()
    if not token:
        raise GrokConfigError("Grok OAuth token 不存在，請重新登入。")
    expires_at = _parse_expiry(entry.get("expires_at"))
    if expires_at and datetime.now(timezone.utc) >= expires_at:
        raise GrokConfigError(
            "Grok OAuth token 已過期。請重新開啟 Grok CLI / Cursor 讓它自動更新登入。"
        )
    team = entry.get("team_name") or entry.get("team_id") or "unknown"
    return token, team


def get_api_key() -> str:
    mode = os.environ.get("GROK_AUTH", "auto").strip().lower()
    api_key = os.environ.get("XAI_API_KEY", "").strip()
    oauth_available = AUTH_FILE.exists()

    if mode == "api_key":
        if not api_key:
            raise GrokConfigError("GROK_AUTH=api_key 但未設定 XAI_API_KEY")
        return api_key

    if mode == "oauth":
        token, _team = load_oauth_token()
        return token

    # auto: 本機有 OAuth 就用 OAuth；雲端（無 auth.json）改用 API key
    if oauth_available and not api_key:
        token, _team = load_oauth_token()
        return token
    if api_key:
        return api_key
    if oauth_available:
        token, _team = load_oauth_token()
        return token
    raise GrokConfigError("請設定 XAI_API_KEY（雲端）或在本機登入 Grok OAuth")


def _is_credits_error(exc: Exception) -> bool:
    if isinstance(exc, PermissionDeniedError):
        return True
    message = str(exc).lower()
    return "permission-denied" in message or "credits or licenses" in message


def get_client() -> OpenAI:
    return OpenAI(
        api_key=get_api_key(),
        base_url="https://api.x.ai/v1",
        timeout=httpx.Timeout(DEFAULT_TIMEOUT),
    )


def _has_images(messages: list[dict[str, Any]]) -> bool:
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "image":
                return True
    return False


def _to_xai_content(content: Any) -> Any:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return str(content)

    parts: list[dict[str, Any]] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        block_type = block.get("type")
        if block_type == "text":
            parts.append({"type": "input_text", "text": block.get("text", "")})
        elif block_type == "image":
            source = block.get("source", {})
            media_type = source.get("media_type", "image/png")
            data = source.get("data", "")
            parts.append(
                {
                    "type": "input_image",
                    "image_url": f"data:{media_type};base64,{data}",
                    "detail": "high",
                }
            )
    return parts or ""


def _extract_response_text(response: Any) -> str:
    output = getattr(response, "output", None)
    if output:
        chunks: list[str] = []
        for item in output:
            content = getattr(item, "content", None) or []
            for part in content:
                if getattr(part, "type", None) == "output_text":
                    text = getattr(part, "text", "")
                    if text:
                        chunks.append(text)
        if chunks:
            return "\n".join(chunks).strip()

    choices = getattr(response, "choices", None)
    if choices:
        message = choices[0].message
        content = getattr(message, "content", "")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            texts = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    texts.append(part.get("text", ""))
                elif hasattr(part, "text"):
                    texts.append(part.text)
            if texts:
                return "\n".join(texts).strip()

    raise RuntimeError("Grok returned an empty response")


def grok_complete(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int = 2000,
    temperature: float = 0.7,
) -> str:
    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    return grok_chat(messages, max_tokens=max_tokens, temperature=temperature)


def grok_chat(
    messages: list[dict[str, Any]],
    *,
    system: str | None = None,
    max_tokens: int = 2000,
    temperature: float = 0.7,
) -> str:
    chat_messages = [m for m in messages if m.get("role") in {"user", "assistant"}]
    try:
        client = get_client()
        model = DEFAULT_MODEL

        if _has_images(chat_messages):
            input_messages: list[dict[str, Any]] = []
            if system:
                input_messages.append({"role": "system", "content": system})
            for message in chat_messages:
                role = message.get("role", "user")
                content = _to_xai_content(message.get("content", ""))
                input_messages.append({"role": role, "content": content})
            response = client.responses.create(
                model=model,
                input=input_messages,
                max_output_tokens=max_tokens,
                temperature=temperature,
                store=False,
            )
            return _extract_response_text(response)

        api_messages: list[dict[str, Any]] = []
        if system:
            api_messages.append({"role": "system", "content": system})
        for message in chat_messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if isinstance(content, list):
                text_parts = [
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("type") == "text"
                ]
                content = "\n".join(text_parts).strip()
            api_messages.append({"role": role, "content": content})

        response = client.chat.completions.create(
            model=model,
            messages=api_messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return _extract_response_text(response)
    except GrokConfigError:
        raise
    except Exception as exc:
        if _is_credits_error(exc):
            raise GrokCreditsError(
                "Console API key 所屬 team 尚無額度。"
                "請改用 Grok 企業 OAuth 登入（預設），或請 IT 開通 API key 額度。"
            ) from exc
        raise