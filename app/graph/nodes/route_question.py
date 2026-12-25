import logging

from langchain_core.language_models import BaseChatModel

from app.graph.chains.router import DIRECT, DOCUMENTS, make_router_chain
from app.graph.state import GraphState

log = logging.getLogger(__name__)


def make_route_question(llm: BaseChatModel | None = None):
    """Build the router used at START (as a conditional edge): returns "documents" or "direct".

    It sees only the question text, never any document. It costs one small model call per message,
    so it is worth having only because small talk then skips retrieval, grading and the long prompt.
    Whenever it is unsure or fails, it returns "documents": a wrong "direct" would answer a real
    question without searching, which is the worse mistake.
    """
    router = make_router_chain(llm)

    def route_question(state: GraphState) -> str:
        try:
            route = router.invoke({"question": state["question"]}).route
        except Exception as e:
            log.warning("routing failed (%s): using documents", str(e)[:120])
            return DOCUMENTS
        log.info("route_question: %s", route)
        return route if route in (DOCUMENTS, DIRECT) else DOCUMENTS

    return route_question
