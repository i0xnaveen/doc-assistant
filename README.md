# DocuChat — Chat With Your Folder

Point it at a folder → it indexes every file → ask questions → get answers grounded in those
files. Local RAG ("chat with your documents"), built **from scratch** (no RAG framework).

See [PLAN.md](./PLAN.md) for the full design and roadmap.

**Stack:** React + Vite (frontend) · Node.js / Express (plain JS, ESM) · Postgres + pgvector · Google Gemini.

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

> **Now supported:** `.txt` / `.md` / `.pdf` / `.docx`, **streaming** answers, and page-level
> citations (PDFs). The local (Ollama) mode comes in a later phase — see PLAN.md.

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
