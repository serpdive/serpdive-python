"""Typed response objects, mirroring the frozen v1 contract.

The source of truth is https://api.serpdive.com/openapi.json (and
`lib/api-types.ts` in the main repo). Fields the API only ships when relevant
(`answer`, `extra_info`, `date`) are Optional here; `raw` always carries the
verbatim payload for anyone who wants the plain dict.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class SearchResult:
    """One delivered result: extracted, cleaned page content."""

    url: str
    content: str
    title: Optional[str] = None
    #: publication date when known, always ISO `YYYY-MM-DD`
    date: Optional[str] = None


@dataclass
class SearchResponse:
    """The full answer to one search."""

    query: str
    results: List[SearchResult]
    #: which model answered (`krill`, `mako` or `moby`)
    model: Optional[str] = None
    response_time_ms: Optional[int] = None
    #: the written answer; only set when `answer=True` was requested
    #: (None when the sources could not support one)
    answer: Optional[str] = None
    #: structured direct-answer block (weather, rates, scores...) when the query has one
    extra_info: Optional[Dict[str, Any]] = None
    #: the verbatim API payload
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SearchResponse":
        results = [
            SearchResult(
                url=item.get("url", ""),
                content=item.get("content", ""),
                title=item.get("title"),
                date=item.get("date"),
            )
            for item in data.get("results", [])
            if isinstance(item, dict)
        ]
        return cls(
            query=data.get("query", ""),
            results=results,
            model=data.get("model"),
            response_time_ms=data.get("response_time_ms"),
            answer=data.get("answer"),
            extra_info=data.get("extra_info"),
            raw=data,
        )
