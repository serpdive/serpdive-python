"""Official Python SDK for SERPdive, the AI Search API.

Quickstart::

    from serpdive import SerpDive

    client = SerpDive(api_key="sd_live_...")  # or set SERPDIVE_API_KEY
    response = client.search("who won the 2026 champions league final", answer=True)
    print(response.answer)
"""

from ._client import AsyncSerpDive, SerpDive
from ._errors import (
    AuthenticationError,
    InvalidRequestError,
    QuotaExceededError,
    RateLimitError,
    SerpDiveError,
    ServerError,
)
from ._types import SearchResponse, SearchResult

__version__ = "0.1.0"

# Forgiving aliases: the brand is written SERPdive, so any reasonable guess at
# the class name imports fine. Canonical (docs, examples) stays SerpDive.
Serpdive = SerpDive
SERPdive = SerpDive
AsyncSerpdive = AsyncSerpDive
AsyncSERPdive = AsyncSerpDive

__all__ = [
    "SerpDive",
    "AsyncSerpDive",
    "SearchResponse",
    "SearchResult",
    "SerpDiveError",
    "AuthenticationError",
    "InvalidRequestError",
    "RateLimitError",
    "QuotaExceededError",
    "ServerError",
    "__version__",
]
