import logging
import threading

from app.config import settings
from app.reranking.base import Reranker, RerankError

log = logging.getLogger(__name__)


class CrossEncoderReranker(Reranker):
    """A cross-encoder reads the question and one passage TOGETHER and scores the pair.
    Much more accurate than comparing two separately computed embeddings, and much
    slower, which is why it only ever sees the few dozen hybrid-search candidates."""

    def __init__(self):
        self.model = settings.reranker_model
        self._encoder = None
        self._lock = threading.Lock()  # one inference at a time: protects RAM, and the lazy load

    def load(self) -> None:
        """Load the model now. Call at startup so the first user doesn't wait for it."""
        with self._lock:
            self._load_locked()

    def _load_locked(self):
        if self._encoder is None:
            # Imported here: torch takes seconds to import and we don't want
            # that cost for code paths (or RERANKER_PROVIDER=none) that never rerank.
            from sentence_transformers import CrossEncoder

            log.info("loading reranker %s ...", self.model)
            self._encoder = CrossEncoder(self.model, max_length=settings.reranker_max_length)
            log.info("reranker ready on device=%s", self._encoder.model.device)
        return self._encoder

    def rerank(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        try:
            with self._lock:
                encoder = self._load_locked()
                scores = encoder.predict(
                    [(query, p) for p in passages],
                    batch_size=settings.reranker_batch_size,
                    show_progress_bar=False,
                )
        except Exception as e:
            raise RerankError(f"Reranking failed: {e}") from e
        return [float(s) for s in scores]  # 0-1 (the model's sigmoid output)
