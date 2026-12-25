"""File storage behind a tiny interface.

Local disk now. On AWS an S3Storage with the same methods replaces it,
so the rest of the code doesn't change.
"""
import hashlib
from pathlib import Path
from typing import BinaryIO

from app.config import settings

CHUNK_SIZE = 1024 * 1024  # read uploads 1 MB at a time


class FileTooLarge(Exception):
    """The upload exceeded the allowed size."""


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):  # blocks keys like "../../etc/passwd"
            raise ValueError(f"Invalid storage key: {key}")
        return target

    def save(self, key: str, fileobj: BinaryIO, max_bytes: int) -> tuple[str, int]:
        """Stream `fileobj` to disk, hashing as we go. Returns (sha256_hex, size_bytes).

        Enforces max_bytes on the bytes actually received, and never leaves a
        partial file behind if anything fails.
        """
        target = self._resolve(key)
        hasher = hashlib.sha256()
        size = 0
        try:
            with open(target, "wb") as out:
                while block := fileobj.read(CHUNK_SIZE):
                    size += len(block)
                    if size > max_bytes:
                        raise FileTooLarge(f"File exceeds {max_bytes} bytes")
                    hasher.update(block)
                    out.write(block)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return hasher.hexdigest(), size

    def path(self, key: str) -> Path:
        return self._resolve(key)

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)


storage = LocalStorage(settings.upload_dir)
