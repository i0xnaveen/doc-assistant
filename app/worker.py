"""Ingestion worker. Run from the project root: uv run python -m app.worker"""
import logging
import signal
import threading

from app.config import settings
from app.db import close_pool, get_pool
from app.embeddings import get_embedder
from app.migration import check_embedding_setup
from app.ingestion.extraction import ExtractionError
from app.ingestion.pipeline import process_document

log = logging.getLogger("worker")

POLL_SECONDS = 2
BACKOFF_BASE_SECONDS = 30  # retry delays: 30s, 60s, 120s ...
MAX_ERROR_CHARS = 500

# FOR UPDATE SKIP LOCKED: two workers running this never get the same row.
# The second branch re-claims jobs whose worker died (stuck in RUNNING too long).
CLAIM_SQL = """
UPDATE ingestion_jobs
SET status = 'RUNNING', locked_at = now(), attempts = attempts + 1
WHERE id = (
    SELECT id FROM ingestion_jobs
    WHERE (status = 'QUEUED' AND run_after <= now())
       OR (status = 'RUNNING' AND locked_at < now() - make_interval(mins => %s))
    ORDER BY id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
RETURNING id, document_id, attempts
"""

stop = threading.Event()


def claim_job():
    with get_pool().connection() as conn:
        return conn.execute(CLAIM_SQL, (settings.job_stale_minutes,)).fetchone()


def mark_done(job_id: int) -> None:
    with get_pool().connection() as conn:
        conn.execute(
            "UPDATE ingestion_jobs SET status = 'DONE', locked_at = NULL, last_error = NULL WHERE id = %s",
            (job_id,),
        )


def mark_failed(job, message: str) -> None:
    """Permanent failure: nothing more will be tried."""
    message = message[:MAX_ERROR_CHARS]
    with get_pool().connection() as conn:
        conn.execute(
            "UPDATE ingestion_jobs SET status = 'FAILED', locked_at = NULL, last_error = %s WHERE id = %s",
            (message, job["id"]),
        )
        conn.execute(
            "UPDATE documents SET status = 'FAILED', error = %s, updated_at = now() WHERE id = %s",
            (message, job["document_id"]),
        )


def retry_or_fail(job, error: Exception) -> None:
    """Transient failure: retry with exponential backoff until attempts run out."""
    message = f"{type(error).__name__}: {error}"[:MAX_ERROR_CHARS]
    if job["attempts"] >= settings.job_max_attempts:
        mark_failed(job, f"Processing failed after {job['attempts']} attempts. {message}")
        return

    delay = BACKOFF_BASE_SECONDS * 2 ** (job["attempts"] - 1)
    log.warning("job %s attempt %d failed, retrying in %ds: %s", job["id"], job["attempts"], delay, message)
    with get_pool().connection() as conn:
        conn.execute(
            """
            UPDATE ingestion_jobs
            SET status = 'QUEUED', locked_at = NULL, last_error = %s,
                run_after = now() + make_interval(secs => %s)
            WHERE id = %s
            """,
            (message, delay, job["id"]),
        )
        conn.execute(
            "UPDATE documents SET status = 'PENDING', updated_at = now() WHERE id = %s",
            (job["document_id"],),
        )


def handle(job, embedder) -> None:
    log.info("job %s: document %s (attempt %d)", job["id"], job["document_id"], job["attempts"])

    # A job that keeps killing its worker (crash, out-of-memory) must not loop forever.
    if job["attempts"] > settings.job_max_attempts:
        mark_failed(job, "Processing kept crashing the worker; giving up")
        return

    try:
        process_document(job["document_id"], embedder)
        mark_done(job["id"])
    except ExtractionError as e:  # permanent: retrying gives the same result
        log.warning("job %s: unreadable file: %s", job["id"], e)
        mark_failed(job, str(e))
    except Exception as e:  # transient: provider down, DB blip, timeout...
        log.exception("job %s: processing error", job["id"])
        retry_or_fail(job, e)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # SIGTERM is what ECS sends on shutdown: finish the current job, then exit.
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    check_embedding_setup()
    embedder = get_embedder()  # once per worker, not per job
    log.info(
        "worker started | model=%s dim=%d max_attempts=%d stale=%dmin",
        embedder.model, settings.embedding_dimension,
        settings.job_max_attempts, settings.job_stale_minutes,
    )

    try:
        while not stop.is_set():
            job = claim_job()
            if job is None:
                stop.wait(POLL_SECONDS)
                continue
            handle(job, embedder)
    finally:
        close_pool()
        log.info("worker stopped")


if __name__ == "__main__":
    main()
