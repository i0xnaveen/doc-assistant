"""Run the graph for one chat message and yield the same ("status" | "token", text) pairs as the
old agent's stream_answer(), so the /chat route and the front end work with either engine."""
from typing import Iterator

from langchain_core.messages import AIMessageChunk

from app.chat.agent import ChatContext, _text
from app.config import settings
from app.graph.const import DIRECT_ANSWER, GENERATE, GRADE_DOCUMENTS, RETRIEVE, REWRITE_QUESTION, WEB_SEARCH
from app.retrieval.web import WebDocument

# Messages are shown when a step FINISHES, naming the step that starts next.
_NEXT_STATUS = {
    REWRITE_QUESTION: "Searching your documents...",
    RETRIEVE: "Checking which passages are relevant...",
}


def _register_sources(ctx: ChatContext, documents: list) -> None:
    """Citation [n] means documents[n - 1] (that is how generate numbers its passages)."""
    ctx.sources.clear()
    for n, d in enumerate(documents, 1):
        if isinstance(d, WebDocument):
            ctx.sources[d.url] = {
                "n": n, "document_id": None, "filename": d.title, "page": None,
                "url": d.url, "snippet": d.content[:300],
            }
        else:
            ctx.sources[d.chunk_id] = {
                "n": n, "document_id": str(d.document_id), "filename": d.filename,
                "page": d.page, "snippet": d.content[:300],
            }


def stream_graph_answer(
    graph, history: list[dict], message: str, ctx: ChatContext, conversation_id: str | None = None
) -> Iterator[tuple[str, str]]:
    has_web = WEB_SEARCH in graph.get_graph().nodes
    config = {
        # Who is asking comes from the verified login, never from the state or the model.
        "configurable": {"user_id": ctx.user_id, "document_ids": ctx.document_ids},
        "tags": ["doc-assistant", settings.llm_provider, "graph"],
        "metadata": {
            "conversation_id": conversation_id,
            "user_id": ctx.user_id,  # the account's UUID; never the email
            "model": f"{settings.llm_provider}/{settings.llm_model}",
            "scope_documents": len(ctx.document_ids) if ctx.document_ids else "all",
            "history_messages": len(history),
            "web_search": has_web,
        },
    }
    start = {"question": message, "history": history, "documents": [], "web_search": False, "generation": ""}

    streamed = False  # did the answer node stream any tokens?
    for mode, data in graph.stream(start, config=config, stream_mode=["messages", "updates"]):
        if mode == "messages":
            chunk, meta = data
            # Only the answer nodes stream text; grading and rewriting also call the model but must stay silent.
            if meta.get("langgraph_node") in (GENERATE, DIRECT_ANSWER) and isinstance(chunk, AIMessageChunk):
                text = _text(chunk.content)
                if text:
                    streamed = True
                    yield "token", text
            continue

        for node, update in data.items():
            update = update or {}
            if "documents" in update:
                _register_sources(ctx, update["documents"])  # kept current, so a cut-off answer still has sources
            if node in (GENERATE, DIRECT_ANSWER) and not streamed and update.get("generation"):
                # An answer written WITHOUT the model (the "could not find it" reply) never streams: send it now.
                streamed = True
                yield "token", update["generation"]
            if node in _NEXT_STATUS:
                yield "status", _NEXT_STATUS[node]
            elif node == GRADE_DOCUMENTS:
                yield "status", "Searching the web..." if (has_web and update.get("web_search")) else "Writing the answer..."
            elif node == WEB_SEARCH:
                yield "status", "Writing the answer..."
