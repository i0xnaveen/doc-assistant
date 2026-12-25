from typing import List, TypedDict

from app.retrieval.search import RetrievedChunk
from app.retrieval.web import WebDocument


class GraphState(TypedDict):
    """
    Represents the state of graph.

    Attributes:
        question: question
        generation: LLM generation
        web_search: whether to add search
        documents: list of documents
    """

    question: str
    history: List[dict]  # earlier messages [{"role", "content"}], for follow-up questions
    generation: str
    web_search: bool
    documents: List[RetrievedChunk | WebDocument]  # chunks (filename, page) and web results (title, url)
