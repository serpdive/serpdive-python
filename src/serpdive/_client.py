"""Sync and async clients for POST api.serpdive.com/v1/search.

Retry policy: 502/503 responses and transport errors are retried (the API
never bills failed requests, so retrying is always safe). 4xx errors are
never retried: the request itself is wrong, or the account is out of
credits, and replaying it cannot help.
"""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any, Dict, Optional

import httpx

from ._errors import ServerError, SerpDiveError, error_from_response
from ._types import SearchResponse

DEFAULT_BASE_URL = "https://api.serpdive.com"
#: Moby reads whole pages; the docs recommend an 80 s client timeout.
DEFAULT_TIMEOUT = 90.0
DEFAULT_MAX_RETRIES = 2
_RETRYABLE_STATUSES = frozenset({502, 503})


def _build_payload(
    query: str,
    model: Optional[str],
    answer: Optional[bool],
    max_results: Optional[int],
    extra: Dict[str, Any],
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"query": query}
    if model is not None:
        payload["model"] = model
    if answer is not None:
        payload["answer"] = answer
    if max_results is not None:
        payload["max_results"] = max_results
    payload.update(extra)
    return payload


def _retry_delay(response: Optional[httpx.Response], attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("retry-after")
        if retry_after:
            try:
                return min(float(retry_after), 10.0)
            except ValueError:
                pass
    return 0.5 * (2**attempt)


def _parse_success(response: httpx.Response) -> SearchResponse:
    try:
        data = response.json()
    except ValueError:
        raise SerpDiveError(
            "The API returned a non-JSON response.", status_code=response.status_code
        ) from None
    if not isinstance(data, dict):
        raise SerpDiveError(
            "The API returned an unexpected payload shape.", status_code=response.status_code
        )
    return SearchResponse.from_dict(data)


def _error_from(response: httpx.Response) -> SerpDiveError:
    try:
        payload: object = response.json()
    except ValueError:
        payload = None
    return error_from_response(response.status_code, payload)


class _BaseClient:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: str,
        timeout: float,
        max_retries: int,
    ) -> None:
        key = api_key or os.environ.get("SERPDIVE_API_KEY")
        if not key:
            raise SerpDiveError(
                "No API key. Pass api_key=... or set the SERPDIVE_API_KEY environment "
                "variable. Create a key at https://serpdive.com/dashboard/keys"
            )
        self._api_key = key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_retries = max(0, int(max_retries))

    @property
    def _search_url(self) -> str:
        return f"{self._base_url}/v1/search"

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }


class SerpDive(_BaseClient):
    """Synchronous SERPdive client.

    >>> client = SerpDive(api_key="sd_live_...")
    >>> response = client.search("latest developments in solid state batteries")
    >>> response.results[0].content
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries)
        self._client = http_client or httpx.Client(timeout=timeout)
        self._owns_client = http_client is None

    def search(
        self,
        query: str,
        *,
        model: Optional[str] = None,
        answer: Optional[bool] = None,
        max_results: Optional[int] = None,
        **extra: Any,
    ) -> SearchResponse:
        """Run one search.

        Args:
            query: What you want to know, plain natural language.
            model: "mako" (fast, the default), "krill" (free and unlimited under
                fair use — smallest payload, one request at a time, low
                priority, no answer) or "moby" (reads whole pages).
            answer: Set True to also get a written answer built from the sources.
            max_results: Hard cap on delivered results (1-10).
            **extra: Forward-compatibility escape hatch; sent verbatim.
        """
        payload = _build_payload(query, model, answer, max_results, extra)
        last_error: Optional[SerpDiveError] = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.post(
                    self._search_url, json=payload, headers=self._headers, timeout=self._timeout
                )
            except httpx.HTTPError as exc:
                last_error = SerpDiveError(f"Could not reach the API: {exc}")
                if attempt < self._max_retries:
                    time.sleep(_retry_delay(None, attempt))
                    continue
                raise last_error from exc
            if response.status_code == 200:
                return _parse_success(response)
            err = _error_from(response)
            if isinstance(err, ServerError) and response.status_code in _RETRYABLE_STATUSES:
                last_error = err
                if attempt < self._max_retries:
                    time.sleep(_retry_delay(response, attempt))
                    continue
            raise err
        raise last_error if last_error else SerpDiveError("Search failed.")

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "SerpDive":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


class AsyncSerpDive(_BaseClient):
    """Asynchronous SERPdive client.

    >>> client = AsyncSerpDive(api_key="sd_live_...")
    >>> response = await client.search("latest developments in solid state batteries")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries)
        self._client = http_client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = http_client is None

    async def search(
        self,
        query: str,
        *,
        model: Optional[str] = None,
        answer: Optional[bool] = None,
        max_results: Optional[int] = None,
        **extra: Any,
    ) -> SearchResponse:
        """Run one search. Same arguments as :meth:`SerpDive.search`."""
        payload = _build_payload(query, model, answer, max_results, extra)
        last_error: Optional[SerpDiveError] = None
        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.post(
                    self._search_url, json=payload, headers=self._headers, timeout=self._timeout
                )
            except httpx.HTTPError as exc:
                last_error = SerpDiveError(f"Could not reach the API: {exc}")
                if attempt < self._max_retries:
                    await asyncio.sleep(_retry_delay(None, attempt))
                    continue
                raise last_error from exc
            if response.status_code == 200:
                return _parse_success(response)
            err = _error_from(response)
            if isinstance(err, ServerError) and response.status_code in _RETRYABLE_STATUSES:
                last_error = err
                if attempt < self._max_retries:
                    await asyncio.sleep(_retry_delay(response, attempt))
                    continue
            raise err
        raise last_error if last_error else SerpDiveError("Search failed.")

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> "AsyncSerpDive":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()
