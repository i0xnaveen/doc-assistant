"""Compare hybrid order with reranked order. From the project root:
   uv run python -m scripts.try_rerank --user Naveen --q "explain me docker"
"""
import argparse
import time

from app.config import settings
from app.embeddings import get_embedder
from app.reranking import get_reranker
from app.retrieval.search import hybrid_search

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--q", required=True)
    ap.add_argument("--candidates", type=int, default=settings.reranker_candidates)
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args()

    hits = hybrid_search(args.user, args.q, get_embedder(),
                         top_k=args.candidates, candidates=args.candidates)
    reranker = get_reranker()
    if reranker is None:
        raise SystemExit("RERANKER_PROVIDER=none")

    t0 = time.perf_counter()
    if hasattr(reranker, "load"):
        reranker.load()  # model load is a one-off cost: keep it out of the timing below
    print(f"model load: {time.perf_counter() - t0:.1f}s ({reranker.model})")

    t = time.perf_counter()
    # Include the filename: it often says what the chunk is about.
    scores = reranker.rerank(args.q, [f"{h.filename}\n{h.content}" for h in hits])
    took = time.perf_counter() - t

    order = sorted(range(len(hits)), key=lambda i: -scores[i])
    print(f"{len(hits)} candidates reranked in {took:.2f}s\n")
    print(f"{'rerank':>6} {'was':>4} {'score':>6}  chunk")
    for new, i in enumerate(order[: args.top], 1):
        h = hits[i]
        print(f"{new:>6} {i + 1:>4} {scores[i]:>6.3f}  {h.filename}  {h.content[:90]!r}")
