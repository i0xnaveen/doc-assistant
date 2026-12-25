from langgraph.graph import END, START, StateGraph

from app.chat.llm import get_llm
from app.embeddings import Embedder
from app.graph.chains.router import DIRECT, DOCUMENTS
from app.graph.const import DIRECT_ANSWER, GENERATE, GRADE_DOCUMENTS, RETRIEVE, REWRITE_QUESTION, WEB_SEARCH
from app.graph.nodes.direct_answer import make_direct_answer_node
from app.graph.nodes.generate import make_generate_node
from app.graph.nodes.grade_documents import make_grade_documents_node
from app.graph.nodes.retrieve import make_retrieve_node
from app.graph.nodes.rewrite_question import make_rewrite_question_node
from app.graph.nodes.route_question import make_route_question
from app.graph.nodes.web_search import make_web_search_node
from app.graph.state import GraphState
from app.reranking import Reranker


def _route_after_grading(state: GraphState) -> str:
    """No relevant document left (web_search is True): try the web. Otherwise answer."""
    return WEB_SEARCH if state["web_search"] else GENERATE


def build_graph(embedder: Embedder, reranker: Reranker | None, web_search: bool = False):
    """The agentic RAG graph:

        START -> route_question -> direct    -> direct_answer -> END               (small talk only)
                                -> documents -> rewrite_question -> retrieve -> grade_documents -> generate -> END

    With web_search=True, "no relevant docs" after grading goes to web_search before generate.

    Run it with the caller's identity in the config, never in the state:

        graph.invoke({"question": q}, config={"configurable": {"user_id": ..., "document_ids": [...]}})

    `web_search=True` needs TAVILY_API_KEY. Like the chat agents, the web-enabled graph is a separate
    graph: with web search off, the web node does not exist in the graph at all.
    """
    llm = get_llm()  # one model object shared by grading and answering

    g = StateGraph(GraphState)
    g.add_node(REWRITE_QUESTION, make_rewrite_question_node(llm))
    g.add_node(RETRIEVE, make_retrieve_node(embedder, reranker))
    g.add_node(GRADE_DOCUMENTS, make_grade_documents_node(llm))
    g.add_node(GENERATE, make_generate_node(llm))

    g.add_node(DIRECT_ANSWER, make_direct_answer_node(llm))
    g.add_conditional_edges(START, make_route_question(llm), {DOCUMENTS: REWRITE_QUESTION, DIRECT: DIRECT_ANSWER})
    g.add_edge(DIRECT_ANSWER, END)
    g.add_edge(REWRITE_QUESTION, RETRIEVE)
    g.add_edge(RETRIEVE, GRADE_DOCUMENTS)
    if web_search:
        g.add_node(WEB_SEARCH, make_web_search_node())
        g.add_conditional_edges(GRADE_DOCUMENTS, _route_after_grading, {WEB_SEARCH: WEB_SEARCH, GENERATE: GENERATE})
        g.add_edge(WEB_SEARCH, GENERATE)
    else:
        g.add_edge(GRADE_DOCUMENTS, GENERATE)
    g.add_edge(GENERATE, END)

    return g.compile().with_config({"run_name": "doc-assistant-graph"})
