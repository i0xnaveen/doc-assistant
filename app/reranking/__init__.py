from app.config import settings
from app.reranking.base import Reranker, RerankError

__all__ = ["Reranker", "RerankError", "get_reranker"]


def get_reranker() -> Reranker | None:
    """Returns None when reranking is switched off (RERANKER_PROVIDER=none),
    so callers just skip the step and keep the hybrid-search order."""
    provider = settings.reranker_provider.lower()
    if provider == "none":
        return None
    if provider == "local":
        from app.reranking.local import CrossEncoderReranker

        return CrossEncoderReranker()
    raise RerankError(f"Unknown RERANKER_PROVIDER '{settings.reranker_provider}'")
