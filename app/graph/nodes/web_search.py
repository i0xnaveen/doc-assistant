import logging

from app.graph.state import GraphState
from app.retrieval import web

log = logging.getLogger(__name__)


def make_web_search_node(search: web.SearchFn | None = None):
    """Build the `web_search` node: add web results to the documents.

    Run it when `web_search` is True (the routing in graph.py decides). It sends ONLY the question text
    to the search provider, never the user's documents. Results are appended after the document chunks
    that survived grading, and `web_search` is reset to False so the graph cannot loop on it.

    `search` is injectable: pass your own function to use another provider, or a stand-in in tests.
    """
    search = search or web.tavily_search()  # fails early, with a clear message, when no key is set

    def web_search(state: GraphState) -> dict:
        documents = list(state.get("documents") or [])
        try:
            added = web.search(state["question"], search)
        except Exception as e:
            # Fail open: no web results is a normal outcome. The answer step then says it could not find it.
            log.warning("web search failed (%s): continuing without web results", str(e)[:150])
            return {"documents": documents, "web_search": False}
        log.info("web_search: added %d results", len(added))
        return {"documents": documents + added, "web_search": False}

    return web_search
