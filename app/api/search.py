import uuid

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.auth import CurrentUserId
from app.embeddings import EmbeddingError
from app.retrieval.retrieve import retrieve

router = APIRouter(tags=["search"])


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[uuid.UUID] | None = None  # None = all of the user's documents
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChunkOut(BaseModel):
    chunk_id: int
    document_id: uuid.UUID
    filename: str
    page: int | None
    content: str
    rerank_score: float | None
    hybrid_score: float
    vec_rank: int | None
    kw_rank: int | None


class SearchResponse(BaseModel):
    reranked: bool
    search_ms: float
    rerank_ms: float
    chunks: list[ChunkOut]


@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest, user_id: CurrentUserId, request: Request):
    """Retrieval only (no LLM): what the chat endpoint will see as context."""
    try:
        result = retrieve(
            user_id, body.question.strip(),
            request.app.state.embedder, request.app.state.reranker,
            body.document_ids, body.top_k,
        )
    except EmbeddingError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Embedding service unavailable: {e}")
    return SearchResponse(
        reranked=result.reranked,
        search_ms=round(result.search_ms, 1),
        rerank_ms=round(result.rerank_ms, 1),
        chunks=[
            ChunkOut(**{k: getattr(c, k) for k in
                        ("chunk_id", "document_id", "filename", "page", "content",
                         "rerank_score", "vec_rank", "kw_rank")},
                     hybrid_score=c.score)
            for c in result.chunks
        ],
    )
