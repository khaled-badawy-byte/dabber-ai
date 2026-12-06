"""Voice transcription and image understanding through the same provider adapter."""
from __future__ import annotations

import base64

import httpx

from app.ai.config import AIConfig
from app.ai.provider import DEFAULT_BASE_URLS, get_provider
from app.core.errors import AIUnavailableError


def transcribe(audio: bytes, mime_type: str, config: AIConfig) -> str:
    """Speech -> text. Raises AIUnavailableError when AI is not configured."""
    get_provider(config)  # raises with the standard Arabic message if disabled
    base = (config.base_url or DEFAULT_BASE_URLS[config.provider]).rstrip("/")

    if config.provider == "openai":
        try:
            with httpx.Client(timeout=config.timeout) as client:
                response = client.post(
                    f"{base}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {config.api_key}"},
                    files={"file": ("voice.ogg", audio, mime_type or "audio/ogg")},
                    data={"model": "whisper-1"},
                )
        except httpx.HTTPError as exc:
            raise AIUnavailableError(f"تعذر تحويل الصوت: {exc}") from exc
        if response.status_code >= 400:
            raise AIUnavailableError(f"خدمة تحويل الصوت رفضت الطلب ({response.status_code})")
        return (response.json().get("text") or "").strip()

    # Gemini takes audio inline
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": "حوّل الكلام ده لنص عربي كما هو، بدون أي إضافات."},
                {"inline_data": {"mime_type": mime_type or "audio/ogg",
                                 "data": base64.b64encode(audio).decode()}},
            ],
        }]
    }
    try:
        with httpx.Client(timeout=config.timeout) as client:
            response = client.post(
                f"{base}/models/{config.model}:generateContent",
                json=payload, headers={"x-goog-api-key": config.api_key or ""},
            )
    except httpx.HTTPError as exc:
        raise AIUnavailableError(f"تعذر تحويل الصوت: {exc}") from exc
    if response.status_code >= 400:
        raise AIUnavailableError(f"خدمة تحويل الصوت رفضت الطلب ({response.status_code})")
    data = response.json()
    parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    return " ".join(p.get("text", "") for p in parts).strip()


def analyze_image(image: bytes, mime_type: str, prompt: str, config: AIConfig) -> str:
    get_provider(config)
    base = (config.base_url or DEFAULT_BASE_URLS[config.provider]).rstrip("/")
    encoded = base64.b64encode(image).decode()

    if config.provider == "openai":
        payload = {
            "model": config.model,
            "max_tokens": config.max_tokens,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url",
                     "image_url": {"url": f"data:{mime_type};base64,{encoded}"}},
                ],
            }],
        }
        try:
            with httpx.Client(timeout=config.timeout) as client:
                response = client.post(
                    f"{base}/chat/completions", json=payload,
                    headers={"Authorization": f"Bearer {config.api_key}"},
                )
        except httpx.HTTPError as exc:
            raise AIUnavailableError(f"تعذر تحليل الصورة: {exc}") from exc
        if response.status_code >= 400:
            raise AIUnavailableError(f"خدمة تحليل الصور رفضت الطلب ({response.status_code})")
        return ((response.json().get("choices") or [{}])[0].get("message") or {}).get("content", "")

    payload = {
        "contents": [{"role": "user", "parts": [
            {"text": prompt},
            {"inline_data": {"mime_type": mime_type, "data": encoded}},
        ]}]
    }
    try:
        with httpx.Client(timeout=config.timeout) as client:
            response = client.post(
                f"{base}/models/{config.model}:generateContent", json=payload,
                headers={"x-goog-api-key": config.api_key or ""},
            )
    except httpx.HTTPError as exc:
        raise AIUnavailableError(f"تعذر تحليل الصورة: {exc}") from exc
    if response.status_code >= 400:
        raise AIUnavailableError(f"خدمة تحليل الصور رفضت الطلب ({response.status_code})")
    data = response.json()
    parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    return " ".join(p.get("text", "") for p in parts).strip()
