from langsmith import traceable

from app.config import settings
from app.embeddings.base import Embedder, EmbeddingError
from app.embeddings.factory import LangChainEmbedder

__all__ = ["Embedder", "EmbeddingError", "get_embedder", "embed_texts", "embed_query"]


def get_embedder() -> Embedder:
    """The only place that creates an embedder."""
    return LangChainEmbedder()


def embed_texts(embedder: Embedder, texts: list[str]) -> list[list[float]]:
    """Embed in batches of settings.embed_batch_size, preserving order."""
    size = settings.embed_batch_size
    vectors: list[list[float]] = []
    for start in range(0, len(texts), size):
        vectors.extend(embedder.embed(texts[start : start + size]))
    return vectors


@traceable(name="embed_query", run_type="embedding",
           process_inputs=lambda i: {"text": i["question"]},
           process_outputs=lambda o: {"dimensions": len(o)})  # don't log 1024 numbers
def embed_query(embedder: Embedder, question: str) -> list[float]:
    """Embed a user question. Documents are embedded as plain text, but queries get the
    model's instruction prefix: skipping it measurably hurts retrieval quality."""
    return embedder.embed([settings.embedding_query_prefix + question])[0]
