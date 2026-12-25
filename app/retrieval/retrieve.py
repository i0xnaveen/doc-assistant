import logging
import time
import uuid
from dataclasses import dataclass, replace

from langsmith import traceable

from app.config import settings
from app.embeddings import Embedder
from app.reranking import RerankError, Reranker
from app.retrieval.search import RetrievedChunk, hybrid_search

log = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk]
    reranked: bool  # False = reranker off or failed; chunks are in hybrid-search order
    search_ms: float
    rerank_ms: float


def _trace_inputs(i: dict) -> dict:
    return {
        "question": i["question"],
        "top_k": i.get("top_k") or settings.retrieval_top_k,
        "document_ids": [str(d) for d in i["document_ids"]] if i.get("document_ids") else "all",
    }


def _trace_outputs(r: "RetrievalResult") -> dict:
    # "documents" is the shape LangSmith renders nicely for a retriever run.
    return {
        "documents": [
            {"page_content": c.content,
             "metadata": {"file": c.filename, "page": c.page, "rerank_score": c.rerank_score, "hybrid_score": c.score}}
            for c in r.chunks
        ],
        "reranked": r.reranked, "search_ms": round(r.search_ms), "rerank_ms": round(r.rerank_ms),
    }


@traceable(name="rerank", run_type="chain",
           process_inputs=lambda i: {"question": i["question"], "candidates": len(i["texts"])},
           process_outputs=lambda scores: {"scores": [round(s, 3) for s in scores]})
def _rerank(reranker: Reranker, question: str, texts: list[str]) -> list[float]:
    return reranker.rerank(question, texts)


@traceable(name="retrieve", run_type="retriever", process_inputs=_trace_inputs, process_outputs=_trace_outputs)
def retrieve(
    user_id: str,
    question: str,
    embedder: Embedder,
    reranker: Reranker | None,
    document_ids: list[uuid.UUID] | None = None,
    top_k: int | None = None,
) -> RetrievalResult:
    """The full retrieval pipeline: hybrid search -> rerank -> top_k.

    Never fails because of the reranker: if it is switched off or errors, the
    hybrid-search order is returned instead, so chat keeps working.
    """
    top_k = top_k or settings.retrieval_top_k
    n_rerank = max(settings.reranker_candidates, top_k)

    t0 = time.perf_counter()
    hits = hybrid_search(
        user_id, question, embedder, document_ids,
        top_k=n_rerank,
        candidates=max(settings.retrieval_candidates, n_rerank),
    )
    search_ms = (time.perf_counter() - t0) * 1000

    if reranker is None or not hits:
        return RetrievalResult(hits[:top_k], False, search_ms, 0.0)

    t1 = time.perf_counter()
    try:
        # The filename often says what a chunk is about, so the reranker sees it too.
        scores = _rerank(reranker, question, [f"{h.filename}\n{h.content}" for h in hits])
    except RerankError as e:
        log.warning("rerank failed (%s): falling back to hybrid order", e)
        return RetrievalResult(hits[:top_k], False, search_ms, (time.perf_counter() - t1) * 1000)
    rerank_ms = (time.perf_counter() - t1) * 1000

    ranked = sorted(
        (replace(h, rerank_score=s) for h, s in zip(hits, scores)),
        key=lambda h: h.rerank_score,
        reverse=True,
    )
    ranked = [h for h in ranked if h.rerank_score >= settings.rerank_min_score][:top_k]

    log.info(
        "retrieve: %d candidates -> %d chunks | search %.0fms rerank %.0fms | top rerank=%.3f (hybrid rank %s)",
        len(hits), len(ranked), search_ms, rerank_ms,
        ranked[0].rerank_score if ranked else 0.0,
        hits.index(next(h for h in hits if h.chunk_id == ranked[0].chunk_id)) + 1 if ranked else "-",
    )
    return RetrievalResult(ranked, True, search_ms, rerank_ms)
