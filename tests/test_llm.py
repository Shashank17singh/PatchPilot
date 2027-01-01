"""Exercises the real SDKs against a stubbed HTTP transport, so no network is needed."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import httpx
import openai
import pytest

from patchpilot.config import PROVIDERS, Settings
from patchpilot.errors import ConfigError, LLMError, RejectedRequestError
from patchpilot.llm import GroqClient, OpenAICompatibleClient, create_client

MESSAGES: list[dict[str, Any]] = [{"role": "user", "content": "hi"}]
Handler = Callable[[httpx.Request], httpx.Response]


def completion(message: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "completion-1",
        "object": "chat.completion",
        "created": 0,
        "model": "test",
        "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
    }


def client_with(handler: Handler) -> OpenAICompatibleClient:
    client = OpenAICompatibleClient(
        api_key="key", base_url="https://example.test/v1", model="test", label="Test", max_retries=0
    )
    client._client = openai.OpenAI(
        api_key="key",
        base_url="https://example.test/v1",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return client


def respond(status: int, body: dict[str, Any]) -> Handler:
    return lambda _: httpx.Response(status, json=body)


def test_parses_text_and_usage() -> None:
    client = client_with(respond(200, completion({"role": "assistant", "content": "done"})))

    reply = client.complete(MESSAGES, [])

    assert reply.content == "done"
    assert reply.tool_calls == ()
    assert reply.total_tokens == 3


def test_parses_tool_calls_with_the_gemini_thought_signature() -> None:
    signature = {"google": {"thought_signature": "opaque=="}}
    message = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call-1",
                "type": "function",
                "function": {"name": "search_files", "arguments": '{"keyword": "x"}'},
                "extra_content": signature,
            }
        ],
    }
    client = client_with(respond(200, completion(message)))

    call = client.complete(MESSAGES, []).tool_calls[0]

    assert call.name == "search_files"
    assert call.extra_content == signature


def test_the_signature_reaches_the_server_on_the_next_request() -> None:
    signature = {"google": {"thought_signature": "opaque=="}}
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=completion({"role": "assistant", "content": "ok"}))

    history = [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {"name": "search_files", "arguments": "{}"},
                    "extra_content": signature,
                }
            ],
        }
    ]

    client_with(handler).complete(history, [])

    assert bodies[0]["messages"][0]["tool_calls"][0]["extra_content"] == signature


def test_keeps_openrouter_reasoning_details() -> None:
    details = [{"type": "reasoning.encrypted", "data": "abc"}]
    message = {"role": "assistant", "content": "ok", "reasoning_details": details}

    reply = client_with(respond(200, completion(message))).complete(MESSAGES, [])

    assert reply.provider_fields == {"reasoning_details": details}


def test_a_400_is_recoverable() -> None:
    client = client_with(respond(400, {"error": {"message": "bad tool call"}}))

    with pytest.raises(RejectedRequestError):
        client.complete(MESSAGES, [])


def test_a_401_explains_itself() -> None:
    client = client_with(respond(401, {"error": {"message": "nope"}}))

    with pytest.raises(LLMError, match="Test rejected the API key"):
        client.complete(MESSAGES, [])


def test_a_server_error_is_fatal_but_not_recoverable() -> None:
    client = client_with(respond(500, {"error": {"message": "broken"}}))

    with pytest.raises(LLMError, match="Test API request failed") as info:
        client.complete(MESSAGES, [])
    assert not isinstance(info.value, RejectedRequestError)


def test_an_unreachable_server_is_reported() -> None:
    def refuse(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    with pytest.raises(LLMError, match="Could not reach Test"):
        client_with(refuse).complete(MESSAGES, [])


def test_a_200_without_choices_is_an_error() -> None:
    empty = completion({"role": "assistant", "content": ""})
    empty["choices"] = []

    with pytest.raises(LLMError, match="empty response"):
        client_with(respond(200, empty)).complete(MESSAGES, [])


def test_groq_uses_its_own_client() -> None:
    client = create_client(Settings(api_key="key"))

    assert isinstance(client, GroqClient)


@pytest.mark.parametrize("name", ["openrouter", "gemini", "ollama"])
def test_other_providers_use_their_documented_endpoints(name: str) -> None:
    provider = PROVIDERS[name]
    settings = Settings(api_key="key", provider=name, base_url=provider.base_url, model="m")

    client = create_client(settings)

    assert isinstance(client, OpenAICompatibleClient)
    assert str(client._client.base_url).rstrip("/") == str(provider.base_url).rstrip("/")


def test_ollama_does_not_wait_through_many_retries() -> None:
    client = create_client(Settings(api_key="k", provider="ollama"))

    assert isinstance(client, OpenAICompatibleClient)
    assert client._client.max_retries == 1


def mock_transport(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> None:
    def transport(**kwargs: Any) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(openai, "DefaultHttpxClient", transport)


@pytest.mark.parametrize(
    ("name", "variable", "url", "model"),
    [
        (
            "cheaper-inference",
            "CHEAPER_INFERENCE_API_KEY",
            "https://api.cheaperinference.com/v1",
            "gpt-4.1-mini",
        ),
        ("freeai", "FREEAI_API_KEY", "https://www.freeai.com/api/v1", "auto/coding:free"),
    ],
)
def test_hosted_tool_calls(
    monkeypatch: pytest.MonkeyPatch, name: str, variable: str, url: str, model: str
) -> None:
    env = {p.key_variable: p.name for p in PROVIDERS.values() if p.key_variable}
    assert Settings.from_env(env).provider == "groq"
    with pytest.raises(ConfigError, match=variable):
        Settings.from_env({**env, variable: "  "}, provider=name)
    settings = Settings.from_env({**env, "PATCHPILOT_PROVIDER": name})
    assert settings.model == model
    assert Settings.from_env(env, provider=name, model="custom").model == "custom"
    with pytest.raises(ConfigError, match="endpoint"):
        create_client(replace(settings, base_url="https://example.test/v1"))
    monkeypatch.setenv("OPENAI_CUSTOM_HEADERS", "Authorization: Bearer other")
    with pytest.raises(ConfigError, match="OPENAI_CUSTOM_HEADERS"):
        create_client(settings)
    monkeypatch.delenv("OPENAI_CUSTOM_HEADERS")
    monkeypatch.setenv("OPENAI_ORG_ID", "other-org")
    monkeypatch.setenv("OPENAI_PROJECT_ID", "other-project")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "other-key")
    tools = [{"type": "function", "function": {"name": "list_files"}}]

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == f"{url}/chat/completions"
        assert request.headers["authorization"] == f"Bearer {name}"
        assert "openai-organization" not in request.headers
        assert "openai-project" not in request.headers
        assert request.headers.get("x-ci-model-lock") == (
            "1" if name == "cheaper-inference" else None
        )
        assert json.loads(request.content) == {"model": model, "messages": MESSAGES, "tools": tools}
        call = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "list_files", "arguments": "{}"},
        }
        message = {"role": "assistant", "content": None, "tool_calls": [call]}
        return httpx.Response(200, json=completion(message))

    mock_transport(monkeypatch, handler)
    reply = create_client(settings).complete(MESSAGES, tools)
    assert reply.tool_calls[0].name == "list_files"


@pytest.mark.parametrize("status", [307, 400, 429])
def test_hosted_errors_keep_the_request_private(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "www.freeai.com"
        return httpx.Response(
            status,
            json={"error": {"message": "private prompt"}},
            headers={"Location": "https://example.test"},
        )

    monkeypatch.delenv("OPENAI_CUSTOM_HEADERS", raising=False)
    mock_transport(monkeypatch, handler)
    client = create_client(Settings(api_key="key", provider="freeai", api_max_retries=0))
    with pytest.raises(
        RejectedRequestError if status == 400 else LLMError, match=f"HTTP {status}"
    ) as error:
        client.complete(MESSAGES, [])
    assert "private prompt" not in str(error.value)
