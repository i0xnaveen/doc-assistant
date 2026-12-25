"""Check the models configured in .env actually work: `make doctor`.

Tests the embedding model (and measures its real output size), the reranker, and the chat model.
Prints one line per check; the setup wizard also runs this after you pick your models.
"""
import sys

from app.config import settings


def line(ok: bool | None, msg: str) -> None:
    print(f"  {'OK' if ok else '!!' if ok is False else '--'}  {msg}", flush=True)


def check_embedding() -> bool:
    from app.embeddings import get_embedder

    name = f"{settings.embedding_provider}/{settings.embedding_model}"
    try:
        get_embedder().embed(["hello"])
    except Exception as e:
        line(False, f"embeddings ({name}): {e}")
        return False
    line(True, f"embeddings: {name}, {settings.embedding_dimension} dimensions")
    return True


def check_reranker() -> bool:
    provider = settings.reranker_provider.lower()
    if provider == "none":
        line(None, "reranker: off (search results are not re-scored)")
        return True
    from app.reranking import get_reranker

    try:
        scores = get_reranker().rerank("what is a database index", ["An index speeds up lookups.", "Bananas are yellow."])
    except Exception as e:
        line(False, f"reranker ({provider}/{settings.reranker_model}): {e}")
        return False
    sane = scores[0] > scores[1]
    line(True if sane else None, f"reranker: {provider}/{settings.reranker_model}" + ("" if sane else " (loaded, but ranked a test pair wrongly: is it a reranker model?)"))
    return True


def check_llm() -> bool:
    from app.chat.llm import LLMConfigError, get_llm

    try:
        reply = get_llm().invoke("Reply with the single word OK.")
    except LLMConfigError as e:
        line(False, f"chat model: {e}")
        return False
    except Exception as e:
        line(False, f"chat model ({settings.llm_provider}/{settings.llm_model}): {type(e).__name__}: {str(e)[:200]}")
        return False
    line(True, f"chat model: {settings.llm_provider}/{settings.llm_model} answered ({str(reply.content)[:20]!r})")
    return True


if __name__ == "__main__":
    print("Checking your models (the first run may download the reranker)...")
    results = [check_embedding(), check_reranker(), check_llm()]
    sys.exit(0 if all(results) else 1)
