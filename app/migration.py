import logging
from pathlib import Path

import psycopg

from app.config import settings

log = logging.getLogger(__name__)


def check_embedding_setup() -> None:
    """Called when the API and the worker start. Warns if some chunks were embedded by another model than
    the fixed one: search results would be poor until `python -m scripts.reembed --apply` is run."""
    with psycopg.connect(settings.database_url) as conn:
        stale = conn.execute(
            "SELECT count(*) FROM chunks WHERE embedding_model <> %s", (settings.embedding_model,)
        ).fetchone()[0]
    if stale:
        log.warning(
            "%d chunks were embedded with a different model than '%s': search quality will be poor until you run "
            "`python -m scripts.reembed --apply`", stale, settings.embedding_model,
        )


def migrate() -> None:
    """Apply every migrations/*.sql file, in name order, once each."""
    files = sorted((Path(__file__).parent / "migrations").glob("*.sql"))
    # A plain connection, not the app pool: the pool registers the vector type on
    # connect, which fails on a fresh database where the extension doesn't exist yet.
    with psycopg.connect(settings.database_url) as conn:  # one transaction: all or nothing
        conn.execute("SELECT pg_advisory_xact_lock(727201)")  # two starting containers cannot migrate at once
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        applied = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
        for f in files:
            if f.name in applied:
                continue
            conn.execute(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            print(f"applied {f.name}")
    print("Migrations up to date.")


if __name__ == "__main__":
    migrate()
