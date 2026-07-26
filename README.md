# DocuChat — Chat With Your Folder

Point it at a folder → it indexes every file → ask questions → get answers grounded in those
files. Local RAG ("chat with your documents"), built **from scratch** (no RAG framework).

See [PLAN.md](./PLAN.md) for the full design and roadmap.

**Stack:** React + Vite (frontend) · Node.js / Express (plain JS, ESM) · Postgres + pgvector · **Google Gemini** (cloud) or **Ollama** (local).

---

## Quick start

### 1. Start Postgres (with pgvector)

```bash
docker compose up -d db
```

### 2. Backend

```bash
cd server
cp .env.example .env         # then put your GEMINI_API_KEY in .env
npm install
npm run migrate              # creates the vector extension + tables
npm run dev                  # API on http://localhost:3001
```

### 3. Frontend

```bash
cd web
npm install
npm run dev                  # UI on http://localhost:5173 (proxies /api to :3001)
```

### 4. Use it

1. Open http://localhost:5173
2. Paste an **absolute path** to a folder containing `.txt` / `.md` / `.pdf` / `.docx` files → **Index**
3. Wait for indexing to finish, then ask a question about the contents.

> **Supported:** `.txt` / `.md` / `.pdf` / `.docx`, **streaming** answers, and page-level
> citations (PDFs).

---

## Run fully local (Ollama)

Swap the cloud provider for a local one — no API key, nothing leaves your machine:

1. Install [Ollama](https://ollama.com) and pull the models:
   ```bash
   ollama pull nomic-embed-text     # embeddings — 768-dim, matches the schema
   ollama pull llama3.1             # chat
   ```
2. In `server/.env` set:
   ```bash
   PROVIDER=ollama
   ```
3. **Re-index.** Vectors from different embedding models aren't comparable, so clear the old
   index first, then index again from the UI:
   ```bash
   curl -X DELETE http://localhost:3001/api/index
   ```

That's it — embeddings and chat now run entirely on your machine.

> `OLLAMA_HOST`, `OLLAMA_EMBEDDING_MODEL`, and `OLLAMA_CHAT_MODEL` are configurable in `.env`.
> If you pick an embedding model with a different dimension, update `vector(768)` in `server/src/db/schema.sql`.

---

## API

| Method | Route                | Body                 | Purpose                        |
|--------|----------------------|----------------------|--------------------------------|
| POST   | `/api/index`         | `{ directoryPath }`  | Start indexing → `{ jobId }`   |
| GET    | `/api/index/:jobId`  | —                    | Indexing progress              |
| DELETE | `/api/index`         | —                    | Clear the whole index          |
| POST   | `/api/chat`          | `{ question }`       | Answer + sources               |
| GET    | `/api/documents`     | —                    | List indexed files             |
| GET    | `/api/health`        | —                    | Health check                   |
