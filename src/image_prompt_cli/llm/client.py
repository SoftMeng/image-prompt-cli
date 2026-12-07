"""OpenAI 兼容端点客户端：裸 httpx，不依赖 langchain。"""

from __future__ import annotations

import base64
import json
import mimetypes
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from image_prompt_cli.models import LLMConfig

_ACCESS_DENIED = ("401", "403", "access denied", "forbidden", "unauthorized", "not authorized")
_QUOTA_EXHAUSTED = ("2056", "用量上限", "quota", "insufficient", "余额不足", "token plan")
_RATE_LIMITED = ("429", "rate limit", "ratelimit", "too many requests")
_UNSUPPORTED_FIELDS = (
    "response_format",
    "temperature",
    "max_tokens",
    "reasoning_effort",
    "reasoning_split",
)
# 端点不认识这个字段（可降级）vs 端点拒绝这个取值（必须报错）
_FIELD_UNKNOWN = (
    "unknown parameter",
    "unrecognized",
    "unsupported parameter",
    "unexpected keyword",
    "extra fields not permitted",
    "not a valid parameter",
)
_VALUE_REJECTED = (
    "invalid reasoning_effort",
    "invalid value",
    "unsupported value",
    "not supported",
    "must be one of",
)


class LLMError(RuntimeError):
    """调用失败。"""


class LLMUnavailable(LLMError):
    """端点拒绝访问或额度耗尽，重试无意义。"""


class LLMTimeout(LLMError):
    """超过请求时限。"""


class LLMUnsupportedOption(LLMError):
    """端点不接受请求里的某个取值，属于配置不兼容，不是调用故障。"""


def endpoint_candidates(base_url: str) -> list[str]:
    """按常见形态给出候选端点，第一个 404 时自动切换下一个。"""
    base = base_url.strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return [base]
    return [f"{base}/chat/completions", f"{base}/v1/chat/completions"]


@dataclass
class LLMClient:
    config: LLMConfig
    timeout: float = 120.0
    max_tokens: int = 32768
    max_retries: int = 4
    endpoints: list[str] = field(default_factory=list)
    dropped_fields: set[str] = field(default_factory=set)
    last_reasoning_chars: int = 0
    _http: httpx.Client = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.endpoints = endpoint_candidates(self.config.base_url)
        # trust_env=False：环境里的代理端口常失效，走代理只会换来连接错误
        self._http = httpx.Client(trust_env=False, timeout=self.timeout)

    def close(self) -> None:
        self._http.close()

    def chat(
        self,
        system: str,
        user: str,
        images: list[Path] | None = None,
        *,
        temperature: float | None = None,
        json_mode: bool = True,
        reasoning_effort: str | None = None,
        reasoning_split: bool = True,
    ) -> str:
        """发起一次对话补全，返回 assistant 文本。"""
        body = self._build_body(
            system, user, images, temperature, json_mode, reasoning_effort, reasoning_split
        )
        last_error = ""
        for _ in range(self.max_retries):
            for endpoint in self.endpoints:
                try:
                    response = self._http.post(
                        endpoint,
                        json=body,
                        headers={
                            "Authorization": f"Bearer {self.config.api_key}",
                            "Content-Type": "application/json",
                        },
                    )
                except httpx.TimeoutException as exc:
                    raise LLMTimeout(f"请求超过 {self.timeout:.0f}s 未响应") from exc
                except httpx.HTTPError as exc:
                    last_error = str(exc)
                    break

                if response.status_code == 200:
                    return self._extract_content(response)

                message = self._error_message(response)
                last_error = f"{response.status_code} {message}"
                if response.status_code == 404:
                    continue
                if response.status_code in (401, 403):
                    raise LLMUnavailable(f"端点拒绝访问（{response.status_code}）：{message}")
                if response.status_code == 400:
                    field = self._unsupported_field(message)
                    if field:
                        self.dropped_fields.add(field)
                        body.pop(field, None)
                        break
                    raise LLMError(f"端点拒绝请求（400）：{message}")
                if response.status_code == 429 or self._matches(message, _RATE_LIMITED):
                    if self._matches(message, _QUOTA_EXHAUSTED):
                        raise LLMUnavailable(f"额度耗尽：{message}")
                    self._backoff()
                    break
                if response.status_code >= 500:
                    self._backoff()
                    break
                raise LLMError(f"端点返回 {response.status_code}：{message}")
            else:
                raise LLMError(f"端点不可达（404）：{last_error}")
        raise LLMError(f"调用失败：{last_error}")

    def _build_body(
        self,
        system: str,
        user: str,
        images: list[Path] | None,
        temperature: float | None,
        json_mode: bool,
        reasoning_effort: str | None,
        reasoning_split: bool,
    ) -> dict[str, Any]:
        content: list[dict[str, Any]] = [{"type": "text", "text": user}]
        for path in images or []:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{_mime_type(path)};base64,{_b64(path)}"},
                }
            )
        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content if images else user},
            ],
            "max_tokens": self.max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if temperature is not None:
            body["temperature"] = temperature
        if reasoning_effort:
            body["reasoning_effort"] = reasoning_effort
        if reasoning_split:
            body["reasoning_split"] = True
        return body

    @staticmethod
    def _matches(message: str, needles: tuple[str, ...]) -> bool:
        lowered = message.lower()
        return any(needle.lower() in lowered for needle in needles)

    def _unsupported_field(self, message: str) -> str | None:
        """判定 400 的性质：取值被拒（报错）还是字段不认（降级去掉）。"""
        lowered = message.lower()
        if self._matches(message, _QUOTA_EXHAUSTED):
            raise LLMUnavailable(f"额度耗尽：{message}")
        field_unknown = self._matches(message, _FIELD_UNKNOWN)
        if (
            "reasoning_effort" in lowered
            and not field_unknown
            and self._matches(message, _VALUE_REJECTED)
        ):
            raise LLMUnsupportedOption(f"端点不接受该 reasoning_effort 取值：{message}")
        for field in _UNSUPPORTED_FIELDS:
            if field in lowered:
                return field
        return None

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except (json.JSONDecodeError, ValueError):
            return response.text[:300]
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                return str(error.get("message") or error)[:300]
            if isinstance(error, str):
                return error[:300]
            return str(payload.get("message") or payload)[:300]
        return str(payload)[:300]

    def _extract_content(self, response: httpx.Response) -> str:
        payload = response.json()
        choices = payload.get("choices") or []
        if not choices:
            raise LLMError(f"响应缺少 choices：{str(payload)[:200]}")
        choice = choices[0]
        if choice.get("finish_reason") == "length":
            raise LLMError(f"输出被 max_tokens（{self.max_tokens}）截断，请调高上限或降低 reasoning_effort")
        message = choice.get("message") or {}
        self.last_reasoning_chars = len(str(message.get("reasoning_content") or ""))
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise LLMError("响应内容为空")
        return content

    def _backoff(self) -> None:
        time.sleep(min(30.0, 2.0 ** random.randint(1, 4)) + random.uniform(0, 1))


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def _mime_type(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "image/png"
