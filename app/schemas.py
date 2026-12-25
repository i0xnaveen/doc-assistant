import uuid
from datetime import datetime

from pydantic import BaseModel


class DocumentOut(BaseModel):
    """What the client sees. storage_key and user_id are deliberately not exposed."""

    id: uuid.UUID
    filename: str
    status: str
    error: str | None = None
    page_count: int | None = None
    chunk_count: int = 0
    size_bytes: int
    created_at: datetime
