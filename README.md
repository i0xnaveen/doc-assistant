# Doc Assistant

Upload your documents (PDF, DOCX, TXT, MD) and ask questions about them. Answers stream in live, with numbered citations that link to the exact passage and page.
Search combines vector and keyword matching, then a reranker; a LangGraph pipeline routes, rewrites, grades and answers only from relevant passages.
Pick any chat model (Groq, OpenAI, Anthropic, Ollama); embeddings and reranking run locally.

```mermaid
flowchart TD
    Q[Your question] --> R{route_question}
    R -- "small talk" --> D[direct_answer]
    R -- "anything else" --> W[rewrite_question]
    W --> RT["retrieve<br/>hybrid search + rerank"]
    RT --> G[grade_documents]
    G -- "some passages relevant" --> GEN[generate]
    G -- "none relevant, web search ON" --> WS[web_search] --> GEN
    G -- "none relevant, web search OFF" --> GEN
```

## Setup

**You need:** [Docker](https://docs.docker.com/get-docker/), [uv](https://docs.astral.sh/uv/getting-started/installation/), Node.js 22+, [Ollama](https://ollama.com) (running), about 8 GB of free RAM, and a chat model key (a free [Groq key](https://console.groq.com/keys) is the easiest).

```bash
git clone <this-repo-url> && cd rag-assistant

make install              # Python environment + all packages
make setup                # asks for your chat model and key, writes .env, downloads the embedding model
docker compose up -d db   # the database
make migrate              # creates the tables
make dev                  # API + worker + web app
```

Open **http://localhost:5173**, register, upload a document, and ask.

**Or run everything in Docker:** `make setup`, then `make docker-up` and open http://localhost:8080 (the first start downloads the models).

`make doctor` checks that your models and keys work. `make help` lists every command.


