"""Optional web search. OFF unless TAVILY_API_KEY is set AND the user switches it on for a message.

Only the question text is sent to the provider (Tavily); the user's documents never are."""
import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from app.config import settings

log = logging.getLogger(__name__)

MAX_CHARS = 1200  # same size as one document chunk, so web results cost about the same in a prompt


@dataclass
class WebDocument:
    """A web search result. Untrusted text from the internet: treat it like any retrieved passage."""

    title: str
    url: str
    content: str


SearchFn = Callable[[str], list[dict]]  # question -> [{"title", "url", "content"}, ...]


def available() -> bool:
    return bool(settings.tavily_api_key)


@lru_cache(maxsize=1)
def tavily_search() -> SearchFn:
    """The default provider. Built once; raises ValueError if no key is configured."""
    if not available():
        raise ValueError("TAVILY_API_KEY is not set (web search needs a key: free at app.tavily.com)")
    from langchain_tavily import TavilySearch
    from langchain_tavily._utilities import TavilySearchAPIWrapper

    tool = TavilySearch(
        max_results=settings.web_search_max_results,
        api_wrapper=TavilySearchAPIWrapper(tavily_api_key=settings.tavily_api_key),
    )

    def search(query: str) -> list[dict]:
        out = tool.invoke({"query": query})
        if not isinstance(out, dict) or out.get("error"):  # the tool reports failures as {"error": ...}
            raise RuntimeError(str(out.get("error") if isinstance(out, dict) else out)[:150])
        return out.get("results", [])

    return search


def to_documents(results: list[dict]) -> list[WebDocument]:
    """Clean provider results: drop entries without a URL or text, cap the text length."""
    return [
        WebDocument(title=r.get("title") or r["url"], url=r["url"], content=r["content"].strip()[:MAX_CHARS])
        for r in results
        if r.get("url") and (r.get("content") or "").strip()
    ]


def search(query: str, search_fn: SearchFn | None = None) -> list[WebDocument]:
    """Search the web. Raises on provider errors (callers decide how to degrade)."""
    return to_documents((search_fn or tavily_search())(query))
