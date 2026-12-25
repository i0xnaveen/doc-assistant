import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.search import router as search_router
from app.chat.agent import build_agent
from app.graph.graph import build_graph
from app.retrieval import web
from app.config import settings
from app.db import close_pool
from app.embeddings import get_embedder
from app.reranking import get_reranker
from app.migration import check_embedding_setup
from app.tracing import configure_tracing, flush_traces

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("httpx", "httpx2", "httpcore", "sentence_transformers", "huggingface_hub"):
    logging.getLogger(noisy).setLevel(logging.WARNING)  # one line per request is just noise
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_tracing()  # before any LangChain call: LangSmith reads its settings once
    check_embedding_setup()  # stored vector size must match the configured model
    # Build the models once, at startup, so the first user doesn't pay for loading them.
    app.state.embedder = get_embedder()
    app.state.reranker = get_reranker()  # None when RERANKER_PROVIDER=none
    if app.state.reranker is not None and hasattr(app.state.reranker, "load"):
        app.state.reranker.load()
    try:
        # The chat engine: the LangGraph graph (default) or the earlier agent (CHAT_ENGINE=agent).
        # Web variants are only built when a search key exists; a request must still switch it on.
        if settings.chat_engine == "graph":
            def build(web_on: bool):
                return build_graph(app.state.embedder, app.state.reranker, web_search=web_on)
        else:
            def build(web_on: bool):
                return build_agent(web_search=web_on)
        app.state.chat_engine = build(False)
        app.state.chat_engine_web = build(True) if web.available() else None
    except Exception as e:  # e.g. no API key: documents and search still work, /chat returns 503
        app.state.chat_engine = None
        app.state.chat_engine_web = None
        log.error("chat engine not available: %s", e)
    log.info("models ready: embedder=%s reranker=%s", app.state.embedder.model,
             app.state.reranker.model if app.state.reranker else "off")
    log.info("chat engine: %s", settings.chat_engine)
    log.info("chat model: %s/%s", settings.llm_provider, settings.llm_model if app.state.chat_engine else "UNAVAILABLE")
    yield
    flush_traces()  # send queued traces before exiting
    close_pool()  # release DB connections on shutdown


app = FastAPI(title="RAG Assistant", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,  # lets the browser send the refresh cookie; origins must be listed explicitly
    allow_methods=["*"],
    allow_headers=["*"],  # includes Authorization
)
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(chat_router)


@app.get("/health", status_code=status.HTTP_200_OK)
def health_check():
    return {"status": "UP"}
