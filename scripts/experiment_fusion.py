"""Experiment: how much weight should keyword search get in the fusion?
   uv run python -m scripts.experiment_fusion
Vector weight is fixed at 1.0; the keyword weight is varied. 1.0 = today's behaviour."""
import functools
import json
from pathlib import Path

import app.retrieval.search as search_mod
from app.embeddings import embed_query as _embed_query, get_embedder
from app.reranking import get_reranker
from app.retrieval.search import hybrid_search
from scripts.eval_retrieval import first_rank, metrics

WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)
data = json.loads(Path("eval/questions.json").read_text())
user, questions = data["user"], [q for q in data["questions"] if q["evidence"]]

# The only things that vary between weights are the candidate order and the candidate SET,
# so cache the two expensive parts: the question embedding and each (question, chunk) rerank score.
search_mod.embed_query = functools.lru_cache(maxsize=None)(lambda emb, q: tuple(_embed_query(emb, q)))
_orig = search_mod.embed_query
search_mod.embed_query = lambda emb, q: list(_orig(emb, q))

embedder, reranker = get_embedder(), get_reranker()
reranker.load()
_cache: dict = {}


def rerank_cached(question, chunks):
    todo = [c for c in chunks if (question, c.chunk_id) not in _cache]
    if todo:
        scores = reranker.rerank(question, [f"{c.filename}\n{c.content}" for c in todo])
        _cache.update({(question, c.chunk_id): s for c, s in zip(todo, scores)})
    return sorted(chunks, key=lambda c: -_cache[(question, c.chunk_id)])


ranks = {w: {"hybrid": [], "rerank": []} for w in WEIGHTS}
for q in questions:
    for w in WEIGHTS:
        hits = hybrid_search(user, q["question"], embedder, top_k=20, candidates=30, w_vec=1.0, w_kw=w)
        ranks[w]["hybrid"].append(first_rank(hits, q["evidence"]))
        ranks[w]["rerank"].append(first_rank(rerank_cached(q["question"], hits), q["evidence"]))

types = sorted({q["type"] for q in questions})
print(f"{len(questions)} answerable questions\n")
print(f"{'keyword weight':>14} | {'--- hybrid order ---':^25} | {'--- after rerank ---':^25}")
print(f"{'':>14} | {'hit@1':>7}{'hit@3':>7}{'MRR':>8} | {'hit@1':>7}{'hit@3':>7}{'MRR':>8}")
for w in WEIGHTS:
    h, r = metrics(ranks[w]["hybrid"]), metrics(ranks[w]["rerank"])
    tag = "  <- today" if w == 1.0 else ("  (vector only)" if w == 0 else "")
    print(f"{w:>14} | {h['hit@1']:>7.0%}{h['hit@3']:>7.0%}{h['mrr']:>8.3f} | {r['hit@1']:>7.0%}{r['hit@3']:>7.0%}{r['mrr']:>8.3f}{tag}")

for stage in ("hybrid", "rerank"):
    print(f"\nhit@1 by question type, {stage}:")
    print(f"{'type':>12}{'n':>4}" + "".join(f"{w:>8}" for w in WEIGHTS))
    for t in types:
        idx = [i for i, q in enumerate(questions) if q["type"] == t]
        print(f"{t:>12}{len(idx):>4}" + "".join(f"{metrics([ranks[w][stage][i] for i in idx])['hit@1']:>8.0%}" for w in WEIGHTS))
