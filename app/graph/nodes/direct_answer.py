from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.chat.llm import get_llm
from app.graph.state import GraphState

_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a friendly document assistant. The user can upload documents and ask questions about them, "
            "and you answer with numbered citations. Reply briefly (one or two sentences) to greetings, thanks and "
            "questions about what you can do. Do NOT answer factual questions or state facts from your own "
            "knowledge: if the user asks one, invite them to ask it about their documents.",
        ),
        ("human", "{question}"),
    ]
)


def make_direct_answer_node(llm: BaseChatModel | None = None):
    """Build the `direct_answer` node: a short reply to small talk, with no retrieval."""
    chain = _PROMPT | (llm or get_llm()) | StrOutputParser()

    def direct_answer(state: GraphState) -> dict:
        return {"generation": chain.invoke({"question": state["question"]}), "documents": []}

    return direct_answer
