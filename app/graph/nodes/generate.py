from langchain_core.language_models import BaseChatModel

from app.graph.chains.generate import inputs_for, make_generate_chain
from app.graph.state import GraphState

NOT_FOUND = "I could not find the answer to this in your documents."


def make_generate_node(llm: BaseChatModel | None = None):
    """Build the `generate` node: write the answer from the documents that survived grading.

    With no documents left there is nothing to answer from, so it says so WITHOUT calling the model
    (no tokens spent, and no chance of an answer from the model's memory).
    """
    chain = make_generate_chain(llm)

    def generate(state: GraphState) -> dict:
        if not state["documents"]:
            return {"generation": NOT_FOUND}
        return {"generation": chain.invoke(inputs_for(state))}

    return generate
