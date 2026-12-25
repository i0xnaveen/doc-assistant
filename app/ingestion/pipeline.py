import logging
import time
import uuid

from pgvector import Vector

from app.db import get_pool
from app.embeddings import Embedder, embed_texts
from app.ingestion.chunking import chunk_pages
from app.ingestion.extraction import ExtractionError, extract_text
from app.storage import storage

log = logging.getLogger(__name__)


def process_document(document_id: uuid.UUID, embedder: Embedder) -> bool:
    """Extract -> chunk -> embed -> store one document.

    Knows nothing about the job queue, so SQS can replace the Postgres queue later.
    Returns False if the document was deleted meanwhile, True once it is READY.
    Raises ExtractionError (permanent) or any other exception (treated as transient).
    """
    pool = get_pool()

    with pool.connection() as conn:
        doc = conn.execute(
            """
            UPDATE documents SET status = 'PROCESSING', updated_at = now()
            WHERE id = %s RETURNING user_id, filename, storage_key
            """,
            (document_id,),
        ).fetchone()
    if doc is None:
        log.info("document %s no longer exists, skipping", document_id)
        return False

    t0 = time.perf_counter()
    path = storage.path(doc["storage_key"])
    if not path.exists():
        raise ExtractionError("Uploaded file is missing from storage")

    pages, page_count = extract_text(path)
    t_extract = time.perf_counter()

    chunks = chunk_pages(pages)
    t_chunk = time.perf_counter()

    # The slow step. No DB transaction is open while we wait for the model.
    vectors = embed_texts(embedder, [c.content for c in chunks])
    t_embed = time.perf_counter()

    rows = [
        (
            document_id,
            doc["user_id"],
            c.index,
            c.content,
            c.page,
            Vector(vec),
            embedder.model,
        )
        for c, vec in zip(chunks, vectors)
    ]

    # One transaction: a document is never left half-stored.
    with pool.connection() as conn:
        updated = conn.execute(
            """
            UPDATE documents
            SET status = 'READY', page_count = %s, chunk_count = %s,
                error = NULL, updated_at = now()
            WHERE id = %s RETURNING id
            """,
            (page_count, len(chunks), document_id),
        ).fetchone()
        if updated is None:  # deleted while we were embedding
            log.info("document %s deleted during processing, discarding", document_id)
            return False

        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))  # idempotent retry
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO chunks
                    (document_id, user_id, chunk_index, content, page, embedding, embedding_model)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                rows,
            )
    t_store = time.perf_counter()

    log.info(
        "document %s READY: %d pages, %d chunks | extract %.2fs chunk %.2fs embed %.2fs store %.2fs",
        document_id, page_count or 0, len(chunks),
        t_extract - t0, t_chunk - t_extract, t_embed - t_chunk, t_store - t_embed,
    )
    return True
