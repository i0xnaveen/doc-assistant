import uuid

from psycopg.types.json import Jsonb

from app.db import get_pool


def create_conversation(user_id: str, title: str, document_ids: list[uuid.UUID] | None) -> dict:
    conv_id = uuid.uuid4()
    with get_pool().connection() as conn:
        return conn.execute(
            """
            INSERT INTO conversations (id, user_id, title, document_ids)
            VALUES (%s, %s, %s, %s)
            RETURNING id, title, document_ids, created_at, updated_at
            """,
            (conv_id, user_id, title[:80], document_ids),
        ).fetchone()


def get_conversation(user_id: str, conv_id: uuid.UUID) -> dict | None:
    """None for both 'missing' and 'not yours', so ids can't be probed."""
    with get_pool().connection() as conn:
        return conn.execute(
            """
            SELECT id, title, document_ids, created_at, updated_at
            FROM conversations WHERE id = %s AND user_id = %s
            """,
            (conv_id, user_id),
        ).fetchone()


def add_message(conv_id: uuid.UUID, role: str, content: str, sources: list[dict] | None = None) -> None:
    with get_pool().connection() as conn:
        conn.execute(
            "INSERT INTO messages (conversation_id, role, content, sources) VALUES (%s, %s, %s, %s)",
            (conv_id, role, content, Jsonb(sources) if sources else None),
        )
        conn.execute("UPDATE conversations SET updated_at = now() WHERE id = %s", (conv_id,))


def recent_messages(conv_id: uuid.UUID, limit: int) -> list[dict]:
    """The last `limit` messages, oldest first."""
    with get_pool().connection() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id = %s ORDER BY id DESC LIMIT %s",
            (conv_id, limit),
        ).fetchall()
    return rows[::-1]


def list_messages(conv_id: uuid.UUID) -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(
            "SELECT id, role, content, sources, created_at FROM messages "
            "WHERE conversation_id = %s ORDER BY id",
            (conv_id,),
        ).fetchall()


def list_conversations(user_id: str, limit: int, offset: int) -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(
            """
            SELECT id, title, document_ids, created_at, updated_at FROM conversations
            WHERE user_id = %s ORDER BY updated_at DESC LIMIT %s OFFSET %s
            """,
            (user_id, limit, offset),
        ).fetchall()


def delete_conversation(user_id: str, conv_id: uuid.UUID) -> bool:
    with get_pool().connection() as conn:
        row = conn.execute(
            "DELETE FROM conversations WHERE id = %s AND user_id = %s RETURNING id",
            (conv_id, user_id),
        ).fetchone()
    return row is not None
