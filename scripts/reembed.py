"""Re-embed every stored chunk with the fixed embedding model (settings.embedding_model).

Only needed if that model was changed in app/config.py: vectors from different models are not comparable.
Chunk text is not re-extracted or re-chunked; only the embeddings change. The vector size must stay the same
(the database column is vector(1024)); a model with another size needs a new migration.

    uv run python -m scripts.reembed              # dry run: shows what would happen
    uv run python -m scripts.reembed --apply      # do it

If it is interrupted, run it again: it continues with the chunks that still need a vector.
"""
import argparse
import time

from app.config import settings
from app.db import close_pool, get_pool
from app.embeddings import embed_texts, get_embedder


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    embedder = get_embedder()  # fails early, with a hint, if Ollama or the model is not reachable
    embedder.embed(["test"])

    with get_pool().connection() as conn:
        rows = conn.execute(
            "SELECT id, content FROM chunks WHERE embedding_model <> %s ORDER BY id", (embedder.model,)
        ).fetchall()
        total = conn.execute("SELECT count(*) AS n FROM chunks").fetchone()["n"]

    print(f"{total} chunks stored; {len(rows)} to embed with '{embedder.model}'")
    if not args.apply:
        print("dry run: nothing changed. Re-run with --apply.")
        return
    if not rows:
        print("nothing to do.")
        return

    t0, done, step = time.perf_counter(), 0, settings.embed_batch_size * 4
    for i in range(0, len(rows), step):
        part = rows[i : i + step]
        vectors = embed_texts(embedder, [r["content"] for r in part])  # raises before any write if it fails
        with get_pool().connection() as conn:
            with conn.transaction():
                conn.cursor().executemany(
                    "UPDATE chunks SET embedding = %s, embedding_model = %s WHERE id = %s",
                    [(v, embedder.model, r["id"]) for r, v in zip(part, vectors)],
                )
        done += len(part)
        print(f"  {done}/{len(rows)}")

    print(f"done in {time.perf_counter() - t0:.1f}s")
    close_pool()


if __name__ == "__main__":
    main()
