import uuid
from dataclasses import dataclass

from pgvector import Vector

from langsmith import traceable

from app.config import settings
from app.db import get_pool
from app.embeddings import Embedder, embed_query

RRF_K = 60  # standard Reciprocal Rank Fusion constant

# Both searches are filtered by user_id (and optionally by document), so one user's
# chunks can never appear in another user's results. Only READY documents are searched.
HYBRID_SQL = """
WITH q AS (
    -- OR the terms instead of AND: a natural-language question contains words that
    -- the answer chunk doesn't, and an AND query would return nothing.
    SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS tsq
),
vec AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY dist) AS rnk
    FROM (
        SELECT c.id, c.embedding <=> %(qvec)s AS dist
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.user_id = %(user_id)s
          AND d.status = 'READY'
          AND (%(doc_ids)s::uuid[] IS NULL OR c.document_id = ANY(%(doc_ids)s::uuid[]))
        ORDER BY c.embedding <=> %(qvec)s
        LIMIT %(candidates)s
    ) t
),
kw AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY score DESC, id) AS rnk
    FROM (
        -- normalization 2 = divide by chunk length, so a long command list that repeats a
        -- word doesn't outrank the chunk that actually explains it.
        SELECT c.id, ts_rank_cd(c.tsv, q.tsq, 2) AS score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id, q
        WHERE c.tsv @@ q.tsq
          AND c.user_id = %(user_id)s
          AND d.status = 'READY'
          AND (%(doc_ids)s::uuid[] IS NULL OR c.document_id = ANY(%(doc_ids)s::uuid[]))
        ORDER BY score DESC
        LIMIT %(candidates)s
    ) t
),
fused AS (
    SELECT COALESCE(v.id, k.id) AS id,
           v.rnk AS vec_rank,
           k.rnk AS kw_rank,
           ( %(w_vec)s::float8 * COALESCE(1.0 / (%(rrf_k)s::int + v.rnk), 0)
           + %(w_kw)s::float8  * COALESCE(1.0 / (%(rrf_k)s::int + k.rnk), 0) )::float8 AS score
    FROM vec v
    FULL OUTER JOIN kw k ON k.id = v.id
)
SELECT f.id AS chunk_id, c.document_id, d.filename, c.page, c.chunk_index, c.content,
       f.score, f.vec_rank, f.kw_rank
FROM fused f
JOIN chunks c ON c.id = f.id
JOIN documents d ON d.id = c.document_id
ORDER BY f.score DESC, f.id
LIMIT %(top_k)s
"""


@dataclass
class RetrievedChunk:
    chunk_id: int
    document_id: uuid.UUID
    filename: str
    page: int | None
    chunk_index: int
    content: str
    score: float
    vec_rank: int | None  # None = not in the vector top candidates
    kw_rank: int | None  # None = no keyword match
    rerank_score: float | None = None  # set by retrieve(); None = not reranked


def _trace_search_inputs(i: dict) -> dict:
    return {
        "question": i["question"],
        "top_k": i.get("top_k"),
        "candidates": i.get("candidates"),
        "document_ids": [str(d) for d in i["document_ids"]] if i.get("document_ids") else "all",
    }


def _trace_search_outputs(chunks: list) -> dict:
    return {"candidates": [
        {"file": c.filename, "page": c.page, "chunk": c.chunk_index, "rrf_score": round(c.score, 5),
         "vector_rank": c.vec_rank, "keyword_rank": c.kw_rank, "preview": c.content[:120]}
        for c in chunks
    ]}


@traceable(name="hybrid_search", run_type="chain",
           process_inputs=_trace_search_inputs, process_outputs=_trace_search_outputs)
def hybrid_search(
    user_id: str,
    question: str,
    embedder: Embedder,
    document_ids: list[uuid.UUID] | None = None,
    top_k: int = 8,
    candidates: int = 30,
    w_vec: float | None = None,
    w_kw: float | None = None,
) -> list[RetrievedChunk]:
    """Vector + keyword search fused with Reciprocal Rank Fusion.

    document_ids=None searches all of the user's READY documents;
    an empty list searches nothing.
    """
    question = question.strip()
    if not question:
        raise ValueError("question must not be empty")
    if top_k < 1 or candidates < top_k:
        raise ValueError("need 1 <= top_k <= candidates")

    qvec = Vector(embed_query(embedder, question))  # embed BEFORE taking a DB connection

    params = {
        "question": question,
        "qvec": qvec,
        "user_id": user_id,
        "doc_ids": document_ids,
        "candidates": candidates,
        "rrf_k": RRF_K,
        "top_k": top_k,
        "w_vec": settings.retrieval_vector_weight if w_vec is None else w_vec,
        "w_kw": settings.retrieval_keyword_weight if w_kw is None else w_kw,
    }
    with get_pool().connection() as conn:
        # Keep scanning the HNSW index until enough rows pass the user/document filter
        # (otherwise a user with few chunks in a big table could get too few results).
        conn.execute("SET LOCAL hnsw.iterative_scan = strict_order")
        rows = conn.execute(HYBRID_SQL, params).fetchall()

    return [RetrievedChunk(**row) for row in rows]
