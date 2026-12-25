import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from psycopg.errors import UniqueViolation

from app.auth import CurrentUserId
from app.config import settings
from app.db import get_pool
from app.ingestion.extraction import SUPPORTED_EXTENSIONS
from app.schemas import DocumentOut
from app.storage import FileTooLarge, storage

router = APIRouter(prefix="/documents", tags=["documents"])

COLUMNS = "id, filename, status, error, page_count, chunk_count, size_bytes, created_at"


def _find_by_hash(conn, user_id: str, sha256: str):
    return conn.execute(
        f"SELECT {COLUMNS}, storage_key FROM documents WHERE user_id = %s AND sha256 = %s",
        (user_id, sha256),
    ).fetchone()


def _create_document(user_id, doc_id, filename, key, sha256, size):
    """Insert the document + its ingestion job in ONE transaction.

    Returns (document_row, created). created=False means the same user already
    has this exact file, so nothing new was queued.
    """
    pool = get_pool()
    old_key = None
    try:
        with pool.connection() as conn:  # commits on clean exit, rolls back on error
            existing = _find_by_hash(conn, user_id, sha256)
            if existing:
                if existing["status"] != "FAILED":
                    return existing, False
                # A failed document can be re-uploaded: replace it.
                old_key = existing["storage_key"]
                conn.execute("DELETE FROM documents WHERE id = %s", (existing["id"],))

            doc = conn.execute(
                f"""
                INSERT INTO documents (id, user_id, filename, storage_key, sha256, size_bytes)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING {COLUMNS}
                """,
                (doc_id, user_id, filename, key, sha256, size),
            ).fetchone()
            conn.execute("INSERT INTO ingestion_jobs (document_id) VALUES (%s)", (doc_id,))
    except UniqueViolation:
        # Race: a parallel upload of the same file committed first.
        with pool.connection() as conn:
            existing = _find_by_hash(conn, user_id, sha256)
        if existing is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Upload conflict, please retry")
        return existing, False

    if old_key:
        storage.delete(old_key)
    return doc, True


@router.post("", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
def upload_document(response: Response, user_id: CurrentUserId, file: UploadFile = File(...)):
    # Display name only: never used as a path on disk.
    filename = Path(file.filename or "").name
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    doc_id = uuid.uuid4()
    key = f"{doc_id}{ext}"  # keeps the extension: extraction needs it

    try:
        sha256, size = storage.save(key, file.file, settings.upload_max_size)
    except FileTooLarge:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File exceeds the {settings.upload_max_size / (1024 * 1024):g} MB limit",
        )

    try:
        if size == 0:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")
        doc, created = _create_document(user_id, doc_id, filename, key, sha256, size)
    except BaseException:
        storage.delete(key)  # never leave an orphan file behind
        raise

    if not created:
        storage.delete(key)  # duplicate: keep the original, drop the new copy
        response.status_code = status.HTTP_200_OK
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(
    user_id: CurrentUserId,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    with get_pool().connection() as conn:
        return conn.execute(
            f"""
            SELECT {COLUMNS} FROM documents
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, limit, offset),
        ).fetchall()


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, user_id: CurrentUserId):
    with get_pool().connection() as conn:
        row = conn.execute(
            f"SELECT {COLUMNS} FROM documents WHERE id = %s AND user_id = %s",
            (document_id, user_id),
        ).fetchone()
    if row is None:  # same answer for "missing" and "not yours"
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return row


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, user_id: CurrentUserId):
    with get_pool().connection() as conn:
        row = conn.execute(
            "DELETE FROM documents WHERE id = %s AND user_id = %s RETURNING storage_key",
            (document_id, user_id),
        ).fetchone()  # chunks and jobs go with it (ON DELETE CASCADE)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    storage.delete(row["storage_key"])
