from pathlib import Path
from typing import ClassVar

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Required: no sensible default, so startup fails loudly if missing.
    database_url: str

    # Embeddings: FIXED, not configurable. Changing the model means changing this code AND re-embedding every chunk
    # (`python -m scripts.reembed --apply`). The 4B model is Ollama's default build: 4-bit quantized (Q4_K_M), 2.5 GB.
    embedding_provider: ClassVar[str] = "ollama"
    embedding_model: ClassVar[str] = "qwen3-embedding:4b"
    embedding_dimension: ClassVar[int] = 1024  # cut from the model's native 2560; matches vector(1024) in migration 001
    # Qwen3-Embedding is trained for this instruction in front of QUESTIONS (documents are embedded as plain text).
    embedding_query_prefix: ClassVar[str] = "Instruct: Given a question, retrieve passages that answer it\nQuery: "
    ollama_host: str = "http://localhost:11434"  # where Ollama runs (not which model)
    embed_batch_size: int = 32

    # Chat LLM: groq | ollama
    llm_provider: str = "groq"  # groq | openai | anthropic | ollama | any LangChain provider you install
    llm_model: str = "openai/gpt-oss-120b"  # for ollama e.g. "qwen3" (must support tool calling)
    llm_temperature: float = 0.2
    llm_timeout_seconds: float = 60
    # Generic key for whichever online provider is selected; GROQ_API_KEY also works.
    llm_api_key: str = Field("", validation_alias=AliasChoices("llm_api_key", "groq_api_key"))
    llm_base_url: str = ""  # optional: an OpenAI-compatible / self-hosted endpoint
    chat_history_messages: int = 10  # previous messages sent to the model
    chat_engine: str = "graph"  # graph (route, retrieve, grade, generate) | agent (the earlier tool-calling agent)
    chat_max_searches: int = 3  # search_documents calls allowed per question

    # Retrieval: hybrid search fetches `retrieval_candidates` per side, the best
    # `reranker_candidates` go to the reranker, and `retrieval_top_k` chunks are returned.
    retrieval_candidates: int = 30
    retrieval_top_k: int = 6
    # Fusion weights for the two searches (see scripts/experiment_fusion.py). Keyword search
    # is down-weighted: at 1.0 it crowded out the right chunk on paraphrased questions.
    retrieval_vector_weight: float = 1.0
    retrieval_keyword_weight: float = 0.25
    # Drop chunks whose rerank score is below this (0 = keep all). Lets the LLM say
    # "nothing relevant found". Needs the evaluation set to tune; don't guess a value.
    rerank_min_score: float = 0.0

    # LangSmith tracing (https://smith.langchain.com). Off unless langsmith_tracing=true AND a key is set.
    # A trace contains the question, the retrieved passages and the answer, so it leaves this machine:
    # set langsmith_hide_content=true to send only the structure and timings.
    langsmith_tracing: bool = False
    langsmith_api_key: str | None = Field(None, validation_alias=AliasChoices("langsmith_api_key", "langchain_api_key"))
    langsmith_project: str = "doc-assistant"
    # Web search (the agentic graph falls back to it when the documents do not answer the question).
    # Only the question text is sent to the provider. Free key: app.tavily.com
    tavily_api_key: str = ""
    web_search_max_results: int = 3
    langsmith_endpoint: str | None = None  # e.g. https://eu.api.smith.langchain.com for the EU region
    langsmith_hide_content: bool = False

    # Browser origins allowed to call the API (the Vite dev server by default).
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Authentication. The access token is a short-lived JWT sent in the Authorization header.
    # The refresh token is a random string kept in an httpOnly cookie and stored hashed in the DB.
    jwt_secret: str  # required; must be long and random (see .env.example)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    refresh_cookie_name: str = "refresh_token"
    cookie_secure: bool = False  # set true when served over HTTPS
    allow_registration: bool = True

    # Reranking: the model is FIXED (a cross-encoder that runs on this machine).
    # RERANKER_PROVIDER=none only switches the step off, for a machine too small to hold the model.
    reranker_provider: str = "local"  # local | none
    reranker_model: ClassVar[str] = "BAAI/bge-reranker-base"
    reranker_candidates: int = 20  # hybrid results sent to the reranker
    reranker_batch_size: int = 16
    reranker_max_length: int = 512  # tokens per (question + chunk) pair; longer is truncated

    # Chunking (characters)
    chunk_max_char: int = 1200
    chunk_overlap_char: int = 150

    # Uploads
    upload_dir: str = "./uploads"
    upload_max_size: int = 25 * 1024 * 1024  # bytes (25 MB)

    # Worker
    job_max_attempts: int = 3
    job_stale_minutes: int = 10

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    @model_validator(mode="after")
    def _check_values(self):
        if self.chunk_overlap_char >= self.chunk_max_char:
            raise ValueError("chunk_overlap_char must be smaller than chunk_max_char")
        if len(self.jwt_secret) < 32:
            raise ValueError("jwt_secret must be at least 32 characters")
        return self


settings = Settings()
