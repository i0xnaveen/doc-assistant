"""LangSmith tracing.

LangChain and LangSmith read their settings from environment variables, but our settings come from
.env through pydantic (which does not export them). configure_tracing() copies them across, once,
at startup, before the first model call (LangSmith caches what it reads).

What a trace of one chat message contains:
  doc-assistant-chat                  the whole agent run (one per user message)
    model call                        what was sent to the LLM and what came back
    search_documents                  the tool call the model made
      retrieve                        question in, ranked passages out
        embed_query                   the question's embedding
        hybrid_search                 vector + keyword candidates and their ranks
        rerank                        cross-encoder scores
    model call                        the final answer, with the passages in the prompt
"""
import logging
import os

from app.config import settings

log = logging.getLogger(__name__)

_TRACING_VARS = ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING")


def configure_tracing() -> bool:
    """Returns True if traces will be sent."""
    enabled = settings.langsmith_tracing and bool(settings.langsmith_api_key)
    if settings.langsmith_tracing and not settings.langsmith_api_key:
        log.warning("langsmith_tracing=true but no langsmith_api_key is set: tracing stays OFF")

    if not enabled:
        for var in _TRACING_VARS:  # our settings win over anything exported in the shell
            os.environ[var] = "false"
        return False

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    if settings.langsmith_endpoint:
        os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    hide = "true" if settings.langsmith_hide_content else "false"
    os.environ["LANGSMITH_HIDE_INPUTS"] = hide
    os.environ["LANGSMITH_HIDE_OUTPUTS"] = hide
    log.info("LangSmith tracing ON -> project %r%s", settings.langsmith_project,
             " (content hidden)" if settings.langsmith_hide_content else "")
    return True


def flush_traces() -> None:
    """Send any traces still queued in the background (call on shutdown)."""
    try:
        from langchain_core.tracers.langchain import wait_for_all_tracers

        wait_for_all_tracers()
    except Exception:  # never let tracing break a shutdown
        log.debug("could not flush traces", exc_info=True)
