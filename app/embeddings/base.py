from typing import Protocol


class EmbeddingError(Exception):
    """Failure while generating embeddings."""


class Embedder(Protocol):

    model: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...