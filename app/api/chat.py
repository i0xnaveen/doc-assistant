import json
import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.auth import CurrentUserId
from app.chat import store
from app.chat.agent import ChatContext, cited_sources, normalize_citations, stream_answer
from app.graph.stream import stream_graph_answer
from app.config import settings
from app.db import get_pool
from app.retrieval import web

log = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] | None = None
    web_search: bool = False  # per message; OFF unless the user switches it on in the chat box


class ConversationOut(BaseModel):
    id: uuid.UUID
    title: str
    document_ids: list[uuid.UUID] | None = None
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    sources: list[dict] | None = None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _delta(stream_id: str, text: str) -> str:
    """OpenAI-style chunk, so any OpenAI-compatible client can read the tokens."""
    return _sse({
        "id": stream_id,
        "object": "chat.completion.chunk",
        "choices": [{"index": 0, "delta": {"content": text}}],
    })


@router.get("/chat/options")
def chat_options(user_id: CurrentUserId):
    """What this server can do, so the UI knows whether to offer the web search switch."""
    return {"web_search_available": web.available()}


@router.post("/chat")
def chat(body: ChatRequest, user_id: CurrentUserId, request: Request):
    """Streams the answer as Server-Sent Events:
       meta (conversation id) -> status* -> OpenAI-style token deltas -> sources -> final -> [DONE]
    """
    engine = request.app.state.chat_engine
    if engine is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The chat model is not configured")
    if body.web_search:
        engine = request.app.state.chat_engine_web
        if engine is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Web search is not set up on this server (TAVILY_API_KEY is missing)"
            )

    message = body.message.strip()
    if not message:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "message must not be blank")

    if body.conversation_id:
        conv = store.get_conversation(user_id, body.conversation_id)
        if conv is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    else:
        if body.document_ids:
            with get_pool().connection() as conn:
                owned = conn.execute(
                    "SELECT count(*) AS n FROM documents WHERE user_id = %s AND id = ANY(%s)",
                    (user_id, list(set(body.document_ids))),
                ).fetchone()["n"]
            if owned != len(set(body.document_ids)):
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
        conv = store.create_conversation(user_id, message[:60], body.document_ids)

    conv_id = conv["id"]
    history = store.recent_messages(conv_id, settings.chat_history_messages)
    store.add_message(conv_id, "user", message)
    ctx = ChatContext(
        user_id=user_id,  # from the verified identity, never from the model
        document_ids=conv["document_ids"],
        embedder=request.app.state.embedder,
        reranker=request.app.state.reranker,
    )

    def events():
        stream_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        yield _sse({"type": "meta", "conversation_id": str(conv_id)})
        answer, last_status, completed = "", None, False
        try:
            run = stream_graph_answer if settings.chat_engine == "graph" else stream_answer
            for kind, text in run(engine, history, message, ctx, str(conv_id)):
                if kind == "status":
                    if text != last_status:
                        last_status = text
                        yield _sse({"type": "status", "message": text})
                else:
                    answer += text
                    yield _delta(stream_id, text)
            completed = True
        except Exception:
            log.exception("chat stream failed (conversation %s)", conv_id)
            yield _sse({"type": "error", "message": "The assistant is temporarily unavailable. Please try again."})
        finally:
            # Also runs if the client disconnects mid-answer: keep what they saw.
            final = normalize_citations(answer)
            sources = cited_sources(final, ctx)
            if final.strip():
                store.add_message(conv_id, "assistant", final, sources)
        if completed:
            yield _sse({"type": "sources", "sources": sources})
            yield _sse({"type": "final", "answer": final})
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},  # no proxy buffering
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    user_id: CurrentUserId,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return store.list_conversations(user_id, limit, offset)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: uuid.UUID, user_id: CurrentUserId):
    conv = store.get_conversation(user_id, conversation_id)
    if conv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return {**conv, "messages": store.list_messages(conversation_id)}


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: uuid.UUID, user_id: CurrentUserId):
    if not store.delete_conversation(user_id, conversation_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
