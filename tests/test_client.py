"""Offline tests: every request is served by httpx.MockTransport, no network."""

import asyncio
import json

import httpx
import pytest

from serpdive import (
    AsyncSerpDive,
    AuthenticationError,
    InvalidRequestError,
    QuotaExceededError,
    RateLimitError,
    SerpDive,
    SerpDiveError,
    ServerError,
)

SUCCESS_BODY = {
    "query": "test query",
    "model": "mako",
    "response_time_ms": 1234,
    "results": [
        {"url": "https://example.com/a", "title": "A", "date": "2026-07-01", "content": "alpha"},
        {"url": "https://example.com/b", "title": None, "content": "beta"},
    ],
}


def make_client(handler, **kwargs):
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return SerpDive(api_key="sd_live_test", http_client=http_client, **kwargs)


def test_search_parses_typed_response():
    def handler(request):
        assert request.url == "https://api.serpdive.com/v1/search"
        assert request.headers["authorization"] == "Bearer sd_live_test"
        return httpx.Response(200, json=SUCCESS_BODY)

    response = make_client(handler).search("test query")
    assert response.query == "test query"
    assert response.model == "mako"
    assert response.response_time_ms == 1234
    assert len(response.results) == 2
    assert response.results[0].url == "https://example.com/a"
    assert response.results[0].date == "2026-07-01"
    assert response.results[1].title is None
    assert response.results[1].date is None
    assert response.answer is None
    assert response.extra_info is None
    assert response.raw == SUCCESS_BODY


def test_answer_and_extra_info_surface():
    body = dict(SUCCESS_BODY, answer="The answer.", extra_info={"type": "weather"})

    def handler(request):
        return httpx.Response(200, json=body)

    response = make_client(handler).search("test query", answer=True)
    assert response.answer == "The answer."
    assert response.extra_info == {"type": "weather"}


def test_none_params_are_not_sent():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json=SUCCESS_BODY)

    make_client(handler).search("test query")
    assert seen == {"query": "test query"}

    seen.clear()
    make_client(handler).search("test query", model="moby", answer=True, max_results=3)
    assert seen == {"query": "test query", "model": "moby", "answer": True, "max_results": 3}


def test_error_mapping():
    cases = [
        (401, "invalid_api_key", AuthenticationError),
        (400, "missing_query", InvalidRequestError),
        (429, "rate_limit_exceeded", RateLimitError),
        (429, "monthly_quota_exceeded", QuotaExceededError),
    ]
    for status, code, exc_type in cases:
        def handler(request, status=status, code=code):
            return httpx.Response(status, json={"error": code, "message": f"human text for {code}"})

        with pytest.raises(exc_type) as excinfo:
            make_client(handler).search("test query")
        assert excinfo.value.code == code
        assert excinfo.value.status_code == status
        assert f"human text for {code}" in str(excinfo.value)


def test_retries_on_503_then_succeeds():
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(
                503,
                json={"error": "server_busy", "message": "busy"},
                headers={"retry-after": "0"},
            )
        return httpx.Response(200, json=SUCCESS_BODY)

    response = make_client(handler).search("test query")
    assert response.query == "test query"
    assert len(calls) == 2


def test_persistent_502_raises_after_retries():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(
            502, json={"error": "search_failed", "message": "failed"}, headers={"retry-after": "0"}
        )

    with pytest.raises(ServerError):
        make_client(handler, max_retries=2).search("test query")
    assert len(calls) == 3


def test_4xx_is_never_retried():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, json={"error": "rate_limit_exceeded", "message": "slow down"})

    with pytest.raises(RateLimitError):
        make_client(handler).search("test query")
    assert len(calls) == 1


def test_api_key_from_env(monkeypatch):
    monkeypatch.setenv("SERPDIVE_API_KEY", "sd_live_env")

    def handler(request):
        assert request.headers["authorization"] == "Bearer sd_live_env"
        return httpx.Response(200, json=SUCCESS_BODY)

    client = SerpDive(http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.search("test query").query == "test query"


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("SERPDIVE_API_KEY", raising=False)
    with pytest.raises(SerpDiveError):
        SerpDive()


def test_async_client_search_and_retry():
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(
                503, json={"error": "server_busy", "message": "busy"}, headers={"retry-after": "0"}
            )
        return httpx.Response(200, json=SUCCESS_BODY)

    async def run():
        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        async with AsyncSerpDive(api_key="sd_live_test", http_client=http_client) as client:
            return await client.search("test query", model="moby")

    response = asyncio.run(run())
    assert response.query == "test query"
    assert len(calls) == 2
