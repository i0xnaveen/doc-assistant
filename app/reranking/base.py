from typing import Protocol


class RerankError(Exception):
    """The reranker failed. Callers should fall back to the un-reranked order."""


class Reranker(Protocol):
    model: str

    def rerank(self, query: str, passages: list[str]) -> list[float]:
        """Relevance of each passage to the query, in the SAME order as `passages`.

        Higher is better. Scores are only comparable within one call, so use them
        to order passages for one question, not to compare across questions.
        """
        ...
