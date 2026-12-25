"""Run the full retrieval pipeline. From the project root:
   uv run python -m scripts.try_search --user Naveen --q "what is encapsulation"
   add --no-rerank to see the plain hybrid-search order
"""
import argparse
import uuid

from app.embeddings import get_embedder
from app.reranking import get_reranker
from app.retrieval.retrieve import retrieve

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--q", required=True)
    ap.add_argument("--docs", nargs="*", help="document ids to restrict the search to")
    ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--no-rerank", action="store_true")
    args = ap.parse_args()

    docs = [uuid.UUID(d) for d in args.docs] if args.docs is not None else None
    reranker = None if args.no_rerank else get_reranker()
    if reranker is not None and hasattr(reranker, "load"):
        reranker.load()

    res = retrieve(args.user, args.q, get_embedder(), reranker, docs, args.top)
    print(f"reranked={res.reranked}  search {res.search_ms:.0f}ms  rerank {res.rerank_ms:.0f}ms\n")
    if not res.chunks:
        print("(no results)")
    for r in res.chunks:
        rr = f"{r.rerank_score:.3f}" if r.rerank_score is not None else "  -  "
        print(f"rerank={rr}  hybrid={r.score:.4f} vec#{r.vec_rank} kw#{r.kw_rank}  p{r.page}  {r.filename}")
        print("   ", r.content[:110].replace("\n", " "))
