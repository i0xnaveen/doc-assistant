# DocuChat — Chat With Your Folder

A personal AI assistant: **point it at a folder → it indexes every file → ask questions →
get answers grounded in those files, with citations.** A local RAG (Retrieval-Augmented
Generation) "chat with your documents" app.

- **Goal:** portfolio project that is both interview-impressive *and* genuinely useful.
- **Stack:** React (frontend) + Node.js (plain JavaScript, backend) — single-language, cohesive.
- **Differentiator:** a fully-local / private mode (Ollama + local embeddings) — works
  offline, zero API cost, your files never leave your machine.

---

## 1. How it works — two pipelines

### Ingestion (run once, or on file change)
1. Walk the target directory, discover files (`.txt`, `.md`, `.pdf`, `.docx`, code, `.csv`).
2. Extract text per file type.
3. Split text into chunks (~1000 chars, ~150 overlap), keep metadata (path, page/line).
4. Generate an **embedding** vector per chunk.
5. Store chunk + embedding + metadata in a vector DB.
6. Record each file's **content hash** so re-runs only re-index changed files.

### Query
1. Embed the user's question → vector similarity search → top-k relevant chunks.
2. Build a prompt: retrieved chunks + question.
3. LLM generates the answer, **streamed** token-by-token to the UI.
4. Return the answer **plus citations** (which files/pages it used).

```
  Folder ──► Loaders ──► Splitter ──► Embeddings ──► [ Vector DB ]
                                                          ▲  │
  Question ──► Embed ──► Similarity search ──────────────┘  │ top-k chunks
                                                            ▼
                                       Prompt (chunks + Q) ──► LLM ──► streamed answer + sources
```

---

## 2. Tech stack (Node.js)

| Concern            | Choice (start)                          | Local / private mode              |
|--------------------|-----------------------------------------|-----------------------------------|
| Backend            | Node.js 20+ / **JavaScript (ESM)** / **Express** | same                     |
| RAG pipeline       | **From scratch** — your own loaders, chunker, retriever (no framework) | same |
| Vector DB          | **pgvector** (Postgres via Docker)      | same (or LanceDB embedded)        |
| Embeddings         | Gemini `gemini-embedding-001` @ 768-dim  | `@xenova/transformers` MiniLM (local) |
| LLM                | Gemini `gemini-flash-latest`            | **Ollama** (e.g. `llama3.1`)      |
| File parsing       | `pdf-parse` (pdf), `mammoth` (docx), `fs` (txt/md/code), `csv-parse` | same |
| Chunking           | Custom `splitText()` — split on paragraphs/sentences, ~1000 chars + overlap | same |
| Streaming          | Server-Sent Events (SSE)                | same                              |
| Frontend           | **React + Vite**, chat UI + sources panel | same                            |

> Alternative backend framework: **Fastify** if you want built-in schema validation and
> a bit more structure while staying in plain JavaScript — Express is the simplest start.

### Why no RAG framework (no LangChain)

The RAG loop is ~150 lines you write yourself — so you **understand and can explain every
step** (chunking, embeddings, cosine similarity, prompt construction). That's a far stronger
interview story than "I called a framework," and it avoids LangChain's heavy dependency tree
and frequent breaking changes. Use thin, single-purpose libraries only where they save real
drudgery (file parsing), and write the rest.

**Core dependencies (thin, single-purpose):**

- `express` — HTTP server + SSE streaming
- `pg` — Postgres client (+ the `pgvector` extension for the vector column)
- `@google/genai` — Gemini embeddings + chat *(or the `ollama` client for local mode)*
- `@xenova/transformers` — local embeddings (private mode)
- `pdf-parse` — PDF text extraction
- `mammoth` — DOCX text extraction
- built-in `fs` / `readdir` — txt / md / code files

Everything else — directory walking, chunking, similarity search (plain SQL), retrieval, and
prompt building — is **your own code**.

---

## 3. Data model (Postgres + pgvector)

```sql
documents (
  id, path, filename, filetype, size_bytes,
  content_hash, status, indexed_at
)

chunks (
  id, document_id, chunk_index, content,
  embedding vector(1536), metadata jsonb   -- page/line/etc.
)

messages (                                 -- optional: chat history
  id, conversation_id, role, content, sources jsonb, created_at
)
```

---

## 4. API contracts (REST)

```
POST   /api/index          { directoryPath }        -> { jobId }        # start ingestion
GET    /api/index/:jobId                             -> { processed, total, status }
POST   /api/chat           { question, convId? }     -> SSE stream: tokens + sources
GET    /api/documents                                -> [ indexed files ]
DELETE /api/index                                    -> clear the index
```

---

## 5. Project structure

```
doc-assistant/
├── server/                     # Node.js + TypeScript backend
│   ├── src/
│   │   ├── index.js            # Express app + routes
│   │   ├── routes/             # index, chat, documents
│   │   ├── services/
│   │   │   ├── ingest.js       # walk dir, load, split, embed, store
│   │   │   ├── retrieve.js     # similarity search
│   │   │   ├── chat.js         # build prompt, call LLM, stream
│   │   │   ├── embeddings.js   # cloud/local embedding provider
│   │   │   └── llm.js          # cloud/local LLM provider
│   │   ├── loaders/            # per-filetype text extraction
│   │   └── db/                 # pgvector client + migrations
│   ├── .env.example
│   └── package.json
├── web/                        # React + Vite frontend
├── docker-compose.yml          # postgres+pgvector (+ optional ollama)
├── README.md
└── PLAN.md                     # this file
```

---

## 6. Phased roadmap

- **Phase 0 — Setup:** repo, Docker (Postgres+pgvector), Express (plain JS, ESM) scaffold, React (Vite) scaffold, `.env`.
- **Phase 1 — MVP (prove the loop):** index `.txt`/`.md` only → chunk → embed → store;
  ask a question → retrieve top-k → LLM answer. No streaming/citations yet. *This is the
  fastest thing to demo — get it working end-to-end first.*
- **Phase 2 — Real documents:** add PDF (`pdf-parse`) + DOCX (`mammoth`); add **citations**
  (return source file/page); add **streaming** answers (SSE).
- **Phase 3 — Robustness:** incremental re-indexing via content hash; indexing **progress
  bar**; conversation history.
- **Phase 4 — Polish & differentiate:** fully-local **Ollama + local embeddings** mode;
  file-watcher auto-reindex; "show sources" UI; deploy + a seeded demo folder; README with
  architecture diagram.

---

## 7. Prerequisites

- Node.js 20+
- Docker (for Postgres + pgvector) — `docker-compose up`
- A Gemini API key (free — https://aistudio.google.com/apikey) **or** Ollama installed locally (for the private mode)

---

## 8. Interview talking points (be ready to discuss)

- **Built the RAG pipeline from scratch** (no framework) — you can walk through every step.
- **Chunking strategy** trade-offs (size vs. overlap; why not whole files).
- **Retrieval quality:** top-k choice, and re-ranking as a future improvement.
- **Why pgvector** (reuse Postgres, SQL + vectors in one place) vs. a dedicated vector DB.
- **Streaming UX** with SSE — why it matters for LLM apps.
- **Local vs. cloud models** — privacy, cost, latency trade-offs.
- **Cost control** — caching, choosing a small embedding model, a cheaper LLM.
- **Incremental indexing** via content hashing — avoid re-embedding unchanged files.
- **Handling large files** — streaming reads, batching embeddings.

---

## 9. Stretch goals

- Re-ranking retrieved chunks for higher answer quality.
- Hybrid search (keyword + vector).
- Multi-folder / workspaces.
- Highlight the exact cited sentence inside the source file.
- Auth + multi-user (turns it into a real product).
