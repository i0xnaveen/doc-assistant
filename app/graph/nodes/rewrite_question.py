import logging

from langchain_core.language_models import BaseChatModel

from app.graph.chains.rewrite import make_rewrite_chain
from app.graph.state import GraphState

log = logging.getLogger(__name__)

_HISTORY_MESSAGES = 6  # the last few turns are enough to resolve "it" / "that"
_MESSAGE_CHARS = 400  # long earlier answers are cut: this prompt should stay small
_MAX_QUESTION_CHARS = 600


def _format_history(history: list[dict]) -> str:
    return "\n".join(f"{m['role']}: {m['content'][:_MESSAGE_CHARS]}" for m in history[-_HISTORY_MESSAGES:])


def make_rewrite_question_node(llm: BaseChatModel | None = None):
    """Build the `rewrite_question` node: turn a follow-up into a standalone question for retrieval.

    The first message of a chat has no history, so it passes through with NO model call. If the model
    fails or returns something unusable, the original question is kept: searching with the user's own
    words is better than not searching.
    """
    chain = make_rewrite_chain(llm)

    def rewrite_question(state: GraphState) -> dict:
        question, history = state["question"], state.get("history") or []
        if not history:
            return {"question": question}
        try:
            rewritten = chain.invoke({"history": _format_history(history), "question": question})
        except Exception as e:
            log.warning("rewrite failed (%s): using the original question", str(e)[:120])
            return {"question": question}
        rewritten = rewritten.strip().strip('"').strip()
        if not rewritten or len(rewritten) > _MAX_QUESTION_CHARS:
            return {"question": question}
        if rewritten != question:
            log.info("rewrite_question: %r -> %r", question, rewritten)
        return {"question": rewritten}

    return rewrite_question
