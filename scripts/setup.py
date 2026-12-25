"""Interactive setup: `make setup`.

Asks which chat model you want (and its API key, only if the provider needs one), writes .env,
then checks that the models work. The embedding model and reranker are fixed: nothing to choose. Run it again any time to change your choices.
"""
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.wizard import ui
from scripts.wizard.catalog import LLM_PROVIDERS
from scripts.wizard.envfile import read_env, write_env

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"


def pick_model(label: str, default: str, suggestions: list[tuple[str, str]] | list[str]) -> str:
    print(f"  Suggestions (you can type any {label} instead):")
    for s in suggestions:
        print(f"    - {s[0]} ({s[1]})" if isinstance(s, tuple) else f"    - {s}")
    return ui.ask(f"{label} name", default=default, required=True)


def step_llm(old: dict) -> dict:
    ui.header("Step 1/2 - Chat model (writes the answers)")
    prev = old.get("LLM_PROVIDER", "groq")
    ids = [p["id"] for p in LLM_PROVIDERS]
    p = LLM_PROVIDERS[ui.choose("Provider", [x["name"] for x in LLM_PROVIDERS], ids.index(prev) if prev in ids else 0)]
    provider = p["id"]
    if provider == "other":
        provider = ui.ask("LangChain provider id (for example: mistralai, google_genai)", required=True)
        ui.info(f"Install its package first:  uv add langchain-{provider.replace('_', '-')}")
    prev_model = old.get("LLM_MODEL") if old.get("LLM_PROVIDER") == provider else None
    model = pick_model("model", prev_model or p["default"], p["examples"]) if p["examples"] else ui.ask("Model name", required=True)
    out = {"LLM_PROVIDER": provider, "LLM_MODEL": model}
    if p["online"]:
        saved = old.get("LLM_API_KEY") or old.get("GROQ_API_KEY") if old.get("LLM_PROVIDER", "groq") == provider else None
        if p.get("key_hint"):
            ui.info(f"Get a key at {p['key_hint']}")
        key = ui.ask_secret("API key (typing is hidden)", have_saved=bool(saved))
        if key:
            out["LLM_API_KEY"] = key
        if p.get("custom_url"):
            url = ui.ask("Custom base URL for an OpenAI-compatible server (Enter for the standard one)", old.get("LLM_BASE_URL", ""))
            out["LLM_BASE_URL"] = url
    else:
        if p.get("note"):
            ui.info(p["note"])
        out["OLLAMA_HOST"] = ui.ask("Ollama address", old.get("OLLAMA_HOST", "http://localhost:11434"))
    return out


def pull_embedding_model(host: str) -> None:
    """The embedding model is fixed. Offer to download it if Ollama is running but does not have it yet."""
    from app.config import settings  # imported late: it needs the .env we just wrote

    model = settings.embedding_model
    try:
        import httpx
        have = {m["name"] for m in httpx.get(f"{host}/api/tags", timeout=3).json().get("models", [])}
    except Exception:
        ui.warn(f"Ollama is not reachable at {host}. Install it from ollama.com and start it, or use Docker (it brings its own).")
        return
    if model in have or f"{model}:latest" in have:
        ui.ok(f"embedding model '{model}' is already on this machine")
    elif shutil.which("ollama") and ui.confirm(f"Download the embedding model '{model}' (2.5 GB) now?"):
        subprocess.run(["ollama", "pull", model])
    else:
        ui.info(f"Run `ollama pull {model}` before starting (Docker does it for you).")


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Run `make setup` in a terminal, or edit .env by hand (see .env.example).")
        return 1
    print(ui.bold("\nDoc Assistant setup"))
    print("Choose your chat model. Keys are stored only in .env (git-ignored, readable by you only).")
    old = read_env(ENV)
    if old.get("LLM_MODEL"):
        ui.info("An existing .env was found: your current choices are the defaults (Enter keeps them).")

    llm = step_llm(old)
    host = llm.get("OLLAMA_HOST") or old.get("OLLAMA_HOST", "http://localhost:11434")

    ui.header("Step 2/2 - Writing .env and checking your models")
    pairs = {**llm}
    pairs["OLLAMA_HOST"] = host
    if "LLM_API_KEY" in pairs and "GROQ_API_KEY" in old:
        pairs["GROQ_API_KEY"] = pairs["LLM_API_KEY"]  # an older key line would otherwise shadow the new one
    if not old.get("JWT_SECRET") or len(old["JWT_SECRET"]) < 32:
        pairs["JWT_SECRET"] = secrets.token_urlsafe(48)
        ui.ok("generated a JWT secret (signs login tokens)")
    pairs.setdefault("COMPOSE_PROFILES", old.get("COMPOSE_PROFILES", "ollama"))  # Docker also runs Ollama
    write_env(ENV, pairs)
    ui.ok("saved to .env")
    pull_embedding_model(host)

    r = subprocess.run([sys.executable, "-m", "scripts.check_models"], cwd=ROOT, capture_output=True, text=True)
    print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if l.startswith("  ") or l.startswith("Checking")))
    if r.returncode != 0:
        ui.warn("Some checks failed (see above). Fix them and run `make doctor`, or run `make setup` again.")
    print(f"\nNext:  {ui.cyan('make migrate')}  then  {ui.cyan('make dev')}   (or {ui.cyan('make docker-up')} for everything in Docker)\n")
    return 0 if r.returncode == 0 else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nSetup cancelled. Nothing was changed after the last 'saved' line.")
        sys.exit(130)
