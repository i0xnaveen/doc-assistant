"""Retrieval evaluation. From the project root:

    uv run python -m scripts.eval_retrieval --validate     # check the evidence phrases exist
    uv run python -m scripts.eval_retrieval                # run the evaluation
    uv run python -m scripts.eval_retrieval --type paraphrase --failures 20

A chunk is "relevant" to a question if it contains the question's evidence phrase.
Labels are text, not chunk ids, so they survive re-chunking and re-ingestion.
"""
import argparse
import json
import re
import statistics
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.db import get_pool
from app.embeddings import get_embedder
from app.reranking import get_reranker
from app.retrieval.retrieve import retrieve
from app.retrieval.search import hybrid_search

QUESTIONS = Path("eval/questions.json")
MODES = ("vector", "keyword", "hybrid", "rerank")
THRESHOLDS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def first_rank(chunks, evidence: str) -> int | None:
    """1-based position of the first chunk containing the evidence, else None."""
    ev = norm(evidence)
    for i, c in enumerate(chunks, 1):
        if ev in norm(c.content):
            return i
    return None


def validate(user: str, questions: list[dict]) -> bool:
    with get_pool().connection() as conn:
        rows = conn.execute("SELECT content FROM chunks WHERE user_id = %s", (user,)).fetchall()
    chunks = [norm(r["content"]) for r in rows]
    bad = 0
    for q in questions:
        if q["evidence"] is None:
            continue
        n = sum(norm(q["evidence"]) in c for c in chunks)
        if n == 0:
            bad += 1
            print(f"  MISSING  {q['id']} {q['question']!r}\n           evidence not in any chunk: {q['evidence'][:80]!r}")
        elif n > 3:
            print(f"  AMBIGUOUS {q['id']} {q['question']!r}: evidence appears in {n} chunks")
    answerable = sum(q["evidence"] is not None for q in questions)
    print(f"{answerable - bad}/{answerable} evidence phrases found in {len(chunks)} chunks")
    return bad == 0


def metrics(ranks: list[int | None]) -> dict:
    n = len(ranks)
    hit = lambda k: sum(r is not None and r <= k for r in ranks) / n
    return {"hit@1": hit(1), "hit@3": hit(3), "hit@6": hit(6),
            "mrr": sum(1 / r for r in ranks if r) / n, "n": n}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--type", help="only questions of this type")
    ap.add_argument("--failures", type=int, default=8, help="how many failing questions to print")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args()

    data = json.loads(QUESTIONS.read_text())
    user, questions = data["user"], data["questions"]
    if args.type:
        questions = [q for q in questions if q["type"] == args.type]

    if args.validate:
        raise SystemExit(0 if validate(user, questions) else 1)

    embedder, reranker = get_embedder(), get_reranker()
    if reranker is not None and hasattr(reranker, "load"):
        reranker.load()
    modes = [m for m in MODES if m != "rerank" or reranker is not None]

    ranks = {m: [] for m in modes}  # per question, aligned with `answerable`
    answerable = [q for q in questions if q["evidence"]]
    unanswerable = [q for q in questions if not q["evidence"]]
    ev_scores, top_scores_ans, top_scores_unans, details = [], [], [], []
    t_start = time.perf_counter()

    for q in questions:
        base = hybrid_search(user, q["question"], embedder, top_k=30, candidates=30)  # fused, best first
        orders = {
            "vector": sorted((c for c in base if c.vec_rank), key=lambda c: c.vec_rank),
            "keyword": sorted((c for c in base if c.kw_rank), key=lambda c: c.kw_rank),
            "hybrid": base[:settings.reranker_candidates],
        }
        if reranker is not None:
            orders["rerank"] = retrieve(user, q["question"], embedder, reranker, top_k=settings.reranker_candidates).chunks

        if not q["evidence"]:
            if "rerank" in orders and orders["rerank"]:
                top_scores_unans.append(orders["rerank"][0].rerank_score)
            continue

        row = {"id": q["id"], "type": q["type"], "question": q["question"]}
        for m in modes:
            r = first_rank(orders[m], q["evidence"])
            ranks[m].append(r)
            row[m] = r
        if "rerank" in orders and orders["rerank"]:
            top_scores_ans.append(orders["rerank"][0].rerank_score)
        if "rerank" in orders and row["rerank"]:
            ev_scores.append(orders["rerank"][row["rerank"] - 1].rerank_score)
        elif "rerank" in orders:
            ev_scores.append(0.0)
        row["top_chunk"] = orders[modes[-1]][0].content[:110].replace("\n", " ") if orders[modes[-1]] else ""
        details.append(row)

    elapsed = time.perf_counter() - t_start
    print(f"\n{len(answerable)} answerable + {len(unanswerable)} unanswerable questions, user={user}, {elapsed:.0f}s")
    print(f"config: chunk {settings.chunk_max_char}/{settings.chunk_overlap_char} | embed {settings.embedding_model} | "
          f"rerank {settings.reranker_model if reranker else 'off'} on {settings.reranker_candidates} candidates | final top_k {settings.retrieval_top_k}\n")

    summary = {m: metrics(ranks[m]) for m in modes}
    print(f"{'':10}{'hit@1':>8}{'hit@3':>8}{'hit@6':>8}{'MRR':>8}")
    for m in modes:
        s = summary[m]
        print(f"{m:10}{s['hit@1']:>8.0%}{s['hit@3']:>8.0%}{s['hit@6']:>8.0%}{s['mrr']:>8.3f}")

    print("\nby question type (hit@1 / MRR):")
    types = sorted({d["type"] for d in details})
    print(f"{'type':14}{'n':>3}" + "".join(f"{m:>16}" for m in modes))
    for t in types:
        idx = [i for i, d in enumerate(details) if d["type"] == t]
        cells = []
        for m in modes:
            s = metrics([ranks[m][i] for i in idx])
            cells.append(f"{s['hit@1']:>6.0%} /{s['mrr']:>6.2f}  ")
        print(f"{t:14}{len(idx):>3}" + "".join(f"{c:>16}" for c in cells))

    final = modes[-1]
    fails = [d for d in details if d[final] is None or d[final] > 3]
    print(f"\n{final} misses (evidence not in top 3): {len(fails)} of {len(details)}")
    for d in fails[:args.failures]:
        print(f"  {d['id']} [{d['type']}] {d['question']!r}")
        print("      ranks: " + "  ".join(f"{m}={d[m]}" for m in modes))
        print(f"      top chunk: {d['top_chunk']!r}")

    if reranker is not None and top_scores_unans and ev_scores:
        print("\nrelevance threshold (rerank score), what a cut-off would do:")
        print(f"  unanswerable questions: top score min {min(top_scores_unans):.3f} median {statistics.median(top_scores_unans):.3f} max {max(top_scores_unans):.3f}")
        print(f"  answerable questions:   top score min {min(top_scores_ans):.3f} median {statistics.median(top_scores_ans):.3f}")
        print(f"  {'threshold':>9}  {'answerable still answered':>26}  {'evidence chunk kept':>20}  {'unanswerable -> nothing found':>30}")
        for t in THRESHOLDS:
            answered = sum(s >= t for s in top_scores_ans) / len(top_scores_ans)
            kept = sum(s >= t for s in ev_scores) / len(ev_scores)
            clean = sum(s < t for s in top_scores_unans) / len(top_scores_unans)
            print(f"  {t:>9}  {answered:>26.0%}  {kept:>20.0%}  {clean:>30.0%}")

    if not args.no_save:
        out = Path("eval/results") / f"{datetime.now():%Y%m%d-%H%M%S}.json"
        out.write_text(json.dumps({
            "config": {k: getattr(settings, k) for k in (
                "chunk_max_char", "chunk_overlap_char", "embedding_model", "reranker_model",
                "reranker_candidates", "retrieval_candidates", "retrieval_top_k")},
            "summary": summary, "details": details,
            "unanswerable_top_scores": top_scores_unans,
            "answerable_top_scores": top_scores_ans,
        }, indent=1))
        print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
