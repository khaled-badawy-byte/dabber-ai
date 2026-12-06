"""Provider adapters so the AI vendor can be swapped from settings alone."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.ai.config import AIConfig
from app.core.errors import AIUnavailableError

DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class AIResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    raw: dict | None = None


class AIProvider:
    name = "base"

    def __init__(self, config: AIConfig) -> None:
        self.config = config

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> AIResponse:
        raise NotImplementedError

    def _post(self, url: str, *, json_body: dict, headers: dict | None = None) -> dict:
        try:
            with httpx.Client(timeout=self.config.timeout) as client:
                response = client.post(url, json=json_body, headers=headers or {})
        except httpx.HTTPError as exc:
            raise AIUnavailableError(f"تعذر الوصول لمزود الذكاء الاصطناعي: {exc}") from exc
        if response.status_code >= 400:
            detail = response.text[:300]
            raise AIUnavailableError(
                f"مزود الذكاء الاصطناعي رفض الطلب ({response.status_code}): {detail}"
            )
        try:
            return response.json()
        except json.JSONDecodeError as exc:  # pragma: no cover
            raise AIUnavailableError("رد المزود غير صالح") from exc


class OpenAICompatibleProvider(AIProvider):
    """Works with OpenAI, OpenRouter, Groq, Ollama and any compatible gateway."""

    name = "openai"

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> AIResponse:
        base = (self.config.base_url or DEFAULT_BASE_URLS["openai"]).rstrip("/")
        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
        }
        if self.config.temperature is not None:
            body["temperature"] = self.config.temperature
        if tools:
            body["tools"] = [{"type": "function", "function": tool} for tool in tools]
            body["tool_choice"] = "auto"
        data = self._post(
            f"{base}/chat/completions",
            json_body=body,
            headers={"Authorization": f"Bearer {self.config.api_key}"},
        )
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        calls = []
        for call in message.get("tool_calls") or []:
            fn = call.get("function") or {}
            try:
                arguments = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {}
            calls.append(ToolCall(id=call.get("id", ""), name=fn.get("name", ""), arguments=arguments))
        usage = data.get("usage") or {}
        return AIResponse(
            text=message.get("content") or "",
            tool_calls=calls,
            tokens_in=int(usage.get("prompt_tokens") or 0),
            tokens_out=int(usage.get("completion_tokens") or 0),
            raw=data,
        )


class GeminiProvider(AIProvider):
    name = "gemini"

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> AIResponse:
        base = (self.config.base_url or DEFAULT_BASE_URLS["gemini"]).rstrip("/")
        system_parts, contents = [], []
        for message in messages:
            role = message.get("role")
            if role == "system":
                system_parts.append({"text": message.get("content", "")})
            elif role == "user":
                contents.append({"role": "user", "parts": [{"text": message.get("content", "")}]})
            elif role == "assistant":
                parts = []
                if message.get("content"):
                    parts.append({"text": message["content"]})
                for call in message.get("tool_calls") or []:
                    parts.append({
                        "functionCall": {
                            "name": call["function"]["name"],
                            "args": json.loads(call["function"]["arguments"] or "{}"),
                        }
                    })
                contents.append({"role": "model", "parts": parts or [{"text": ""}]})
            elif role == "tool":
                contents.append({
                    "role": "user",
                    "parts": [{
                        "functionResponse": {
                            "name": message.get("name", "tool"),
                            "response": {"result": message.get("content", "")},
                        }
                    }],
                })

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": self.config.max_tokens},
        }
        if self.config.temperature is not None:
            body["generationConfig"]["temperature"] = self.config.temperature
        if system_parts:
            body["systemInstruction"] = {"parts": system_parts}
        if tools:
            body["tools"] = [{
                "functionDeclarations": [
                    {
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                    }
                    for tool in tools
                ]
            }]

        data = self._post(
            f"{base}/models/{self.config.model}:generateContent",
            json_body=body,
            headers={"x-goog-api-key": self.config.api_key or ""},
        )
        candidates = data.get("candidates") or [{}]
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text_parts, calls = [], []
        for index, part in enumerate(parts):
            if "text" in part:
                text_parts.append(part["text"])
            if "functionCall" in part:
                fn = part["functionCall"]
                calls.append(
                    ToolCall(
                        id=f"gemini-{index}",
                        name=fn.get("name", ""),
                        arguments=fn.get("args") or {},
                    )
                )
        usage = data.get("usageMetadata") or {}
        return AIResponse(
            text="\n".join(text_parts).strip(),
            tool_calls=calls,
            tokens_in=int(usage.get("promptTokenCount") or 0),
            tokens_out=int(usage.get("candidatesTokenCount") or 0),
            raw=data,
        )


def get_provider(config: AIConfig) -> AIProvider:
    if not config.enabled:
        raise AIUnavailableError(
            "ميزات الذكاء الاصطناعي غير مفعّلة. ضيف مفتاح المزود من إعدادات الإدارة "
            "(AI_PROVIDER / AI_API_KEY / AI_MODEL) وباقي النظام شغال عادي"
        )
    if config.provider == "gemini":
        return GeminiProvider(config)
    if config.provider == "openai":
        return OpenAICompatibleProvider(config)
    raise AIUnavailableError("مزود الذكاء الاصطناعي غير معروف")
