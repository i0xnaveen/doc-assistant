from langchain_core.runnables import RunnableConfig

from app.embeddings import Embedder
from app.graph.state import GraphState
from app.reranking import Reranker
from app.retrieval.retrieve import retrieve


def make_retrieve_node(embedder: Embedder, reranker: Reranker | None):
    """Build the `retrieve` node. The embedder and reranker live as long as the app, so they are bound here once.

    Per-request values come from the run's config, never from the graph state (which the model's
    text could end up influencing):

        graph.invoke({"question": q}, config={"configurable": {"user_id": "...", "document_ids": [...]}})
    """

    def retrieve_node(state: GraphState, config: RunnableConfig) -> dict:
        """Hybrid search -> rerank for the user's documents; fills state["documents"]."""
        settings = config.get("configurable", {})
        user_id = settings.get("user_id")
        if not user_id:
            raise ValueError("retrieve node: config['configurable']['user_id'] is required (data is per user)")

        result = retrieve(
            user_id,
            state["question"],
            embedder,
            reranker,
            document_ids=settings.get("document_ids"),  # None = search all of the user's documents
        )
        return {"documents": result.chunks, "question": state["question"]}

    return retrieve_node
