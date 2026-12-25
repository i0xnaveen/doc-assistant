from langchain.embeddings import init_embeddings

from app.config import settings
from app.embeddings.base import Embedder, EmbeddingError


class LangChainEmbedder(Embedder):
    """Adapts LangChain's `Embeddings` to our small Embedder interface, and checks the result (count and
    dimension) so a wrong setup fails loudly instead of corrupting the index. The model is fixed (see config.py)."""

    def __init__(self) -> None:
        self.model = settings.embedding_model
        self.dimension = settings.embedding_dimension
        try:
            self._embeddings = init_embeddings(
                self.model,
                provider=settings.embedding_provider,
                base_url=settings.ollama_host,
                dimensions=self.dimension,  # Matryoshka-truncate to the size of our vector column
            )
        except (ImportError, ValueError) as e:
            raise EmbeddingError(f"Cannot create the embedder: {e}") from e

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            vectors = self._embeddings.embed_documents(texts)
        except Exception as e:
            raise EmbeddingError(
                f"Embedding request failed: {e}. Is Ollama running at {settings.ollama_host}, "
                f"and is the model pulled (`ollama pull {self.model}`)?"
            ) from e
        if len(vectors) != len(texts):
            raise EmbeddingError(f"Expected {len(texts)} embeddings, received {len(vectors)}")
        for v in vectors:
            if len(v) != self.dimension:
                raise EmbeddingError(f"Model '{self.model}' returned {len(v)}-dimensional vectors, expected {self.dimension}")
        return vectors
