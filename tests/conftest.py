"""共享夹具：PromptDoc 构造器、离线 httpx 替身与假 Chat Completions 响应。"""

from __future__ import annotations

import json
import threading
from typing import Any

import httpx
import pytest

from image_prompt_cli.models import PromptDoc

# 5 段式默认内容：够长、无黑名单词、无硬换行，可直接当作"干净提示词"。
VALID_SECTION_CONTENT: dict[str, str] = {
    "人物": "黑色短发，侧身站立，视线看向画面右侧",
    "服装": "灰色宽版针织衫，白色直筒牛仔裤",
    "环境": "黄昏街道，暖光从左侧窗户照入",
    "构图镜头": "中景，平视，主体居右，背景虚化",
    "氛围质感": "低饱和暖调，空气中有细微尘埃",
}

CLEAN_FINAL_PROMPT = (
    "一位黑色短发的女性侧身站在黄昏街道上，穿灰色宽版针织衫与白色直筒牛仔裤，"
    "暖光从左侧窗户照入，中景平视构图，背景虚化，低饱和暖色调，画面安静。"
)


def default_sections() -> list[dict[str, str]]:
    """按标准顺序给出 5 段式内容。"""
    return [{"name": name, "content": content} for name, content in VALID_SECTION_CONTENT.items()]


def chat_completion(
    content: str,
    *,
    finish_reason: str = "stop",
    reasoning_content: str = "",
) -> dict[str, Any]:
    """构造 OpenAI 兼容的 Chat Completions 响应体。"""
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if reasoning_content:
        message["reasoning_content"] = reasoning_content
    return {
        "id": "chatcmpl-fake",
        "object": "chat.completion",
        "created": 0,
        "model": "fake-model",
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": finish_reason,
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


def error_response(status_code: int, message: str) -> httpx.Response:
    """构造 OpenAI 兼容的错误响应。"""
    return httpx.Response(
        status_code,
        json={"error": {"message": message, "type": "invalid_request_error"}},
    )


class HTTPScript:
    """按调用顺序回放预设 httpx.Response 的 httpx 替身。"""

    def __init__(self) -> None:
        self.responses: list[httpx.Response] = []
        self.calls: list[dict[str, Any]] = []

    def ok(self, content: str = "ok", **kwargs: Any) -> httpx.Response:
        """排一个 200 响应。"""
        return httpx.Response(200, json=chat_completion(content, **kwargs))

    def error(self, status_code: int, message: str) -> httpx.Response:
        """排一个错误响应。"""
        return error_response(status_code, message)

    def queue(self, *responses: httpx.Response) -> "HTTPScript":
        """把响应按调用顺序排进回放队列。"""
        self.responses.extend(responses)
        return self

    @property
    def call_count(self) -> int:
        return len(self.calls)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """把 httpx.Client.post 换成离线替身。"""
        script = self

        def fake_post(client_self, url, **kwargs):
            index = len(script.calls)
            script.calls.append(
                {
                    "url": url,
                    "body": dict(kwargs.get("json") or {}),
                    "headers": kwargs.get("headers") or {},
                    "index": index,
                }
            )
            if index < len(script.responses):
                return script.responses[index]
            return script.responses[-1]

        monkeypatch.setattr(httpx.Client, "post", fake_post)


class LLMStub:
    """按调用顺序回放预设 assistant 文本的 httpx 替身。"""

    def __init__(self) -> None:
        self.contents: list[str] = []
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def queue(self, *texts: str) -> "LLMStub":
        """把 assistant 文本按调用顺序排进回放队列。"""
        self.contents.extend(texts)
        return self

    @property
    def call_count(self) -> int:
        return len(self.calls)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """把 httpx.Client.post 换成离线替身。"""
        stub = self

        def fake_post(client_self, url, **kwargs):
            with stub._lock:
                index = len(stub.calls)
                if index < len(stub.contents):
                    content = stub.contents[index]
                elif stub.contents:
                    content = stub.contents[-1]
                else:
                    content = ""
                stub.calls.append(
                    {
                        "url": url,
                        "body": dict(kwargs.get("json") or {}),
                        "headers": kwargs.get("headers") or {},
                        "index": index,
                    }
                )
            return httpx.Response(200, json=chat_completion(content))

        monkeypatch.setattr(httpx.Client, "post", fake_post)


@pytest.fixture
def llm_stub(monkeypatch: pytest.MonkeyPatch) -> LLMStub:
    """离线替换 httpx.Client.post，让整个流程不触网。"""
    stub = LLMStub()
    stub.install(monkeypatch)
    return stub


@pytest.fixture
def http_script(monkeypatch: pytest.MonkeyPatch) -> HTTPScript:
    """离线替换 httpx.Client.post，按序回放预设响应。"""
    script = HTTPScript()
    script.install(monkeypatch)
    return script


@pytest.fixture
def make_doc_payload():
    """构造符合 PromptDoc 契约的 JSON 载荷。"""

    def _make(
        final_prompt: str = CLEAN_FINAL_PROMPT,
        title: str = "黄昏街角",
        thinking: str = "先定光线，再落人物与服装。",
        sections: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        return {
            "title": title,
            "thinking": thinking,
            "sections": default_sections() if sections is None else sections,
            "final_prompt": final_prompt,
        }

    return _make


@pytest.fixture
def make_doc():
    """构造 PromptDoc 实例。"""

    def _make(**kwargs: Any) -> PromptDoc:
        payload: dict[str, Any] = {
            "title": "黄昏街角",
            "thinking": "先定光线，再落人物与服装。",
            "sections": default_sections(),
            "final_prompt": CLEAN_FINAL_PROMPT,
        }
        payload.update(kwargs)
        return PromptDoc.model_validate(payload)

    return _make


@pytest.fixture
def fake_config():
    """构造一份指向假端点的 LLMConfig。"""
    from image_prompt_cli.models import LLMConfig

    return LLMConfig(base_url="https://fake.local/v1", api_key="fake-key", model="fake-model")


@pytest.fixture
def dumps():
    """把载荷序列化成模型风格的 JSON 文本。"""

    def _dumps(payload: Any) -> str:
        return json.dumps(payload, ensure_ascii=False)

    return _dumps
