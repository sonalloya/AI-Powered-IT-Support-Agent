# AI-Powered IT Support Agent

> A web-based, conversational IT helpdesk assistant built with **Generative AI** and **Agentic AI** principles.
> The system accepts natural-language IT queries and troubleshoots issues step by step using a locally-running LLM.

---

## Current Phase: Phase 5B — Frontend/UI Integration & Ticket Display

Phase 5B enhances the browser interface to natively support all agentic capabilities:
session persistence (`sessionStorage`), category/confidence badges, follow-up indicators,
RAG sources accordions, resolution checkmarks, interactive escalation cards,
and ticket details/history modal dialogs (`GET /api/tickets/{ticket_id}`).

| Layer          | Technology                                   |
|----------------|----------------------------------------------|
| Frontend       | HTML5 · Modern Vanilla CSS · ES6 JavaScript  |
| Backend        | Python · FastAPI · Uvicorn                   |
| Classifier     | **Granite 3.2 2B** — `backend/agent/classifier.py` |
| Follow-Up Agent| **Granite 3.2 2B** — `backend/agent/followup.py`   |
| Resolution Agt | **Granite 3.2 2B** — `backend/agent/resolution.py` |
| Ticket Service | **Granite 3.2 2B** — `backend/agent/ticket.py`     |
| Ticket Store   | JSON Storage — `backend/agent/ticket_store.py`|
| Session Store  | In-Memory & `sessionStorage` (Phase 5B)      |
| Chat LLM       | **Ollama** — `granite3.2:2b`                |
| Embedding Model| **Ollama** — `nomic-embed-text`              |
| RAG Retriever  | `backend/rag/retriever.py` (Category-Aware)  |
| Vector Store   | **ChromaDB** — `backend/rag/vector_store.py` |
| Knowledge Base | `knowledge_base/*.md` (7 articles indexed)   |

---

## Folder Structure

```
AI-Powered IT Support Agent/
│
├── frontend/
│   ├── index.html                   # Chat UI
│   ├── css/
│   │   └── style.css                # Design system, dark theme
│   └── js/
│       └── app.js                   # Chat logic, fetch, health polling
│
├── backend/
│   ├── main.py                      # FastAPI — full agentic pipeline + ticket endpoints
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── classifier.py            # Granite-powered IT issue classifier (Phase 4A)
│   │   ├── followup.py              # Information sufficiency & single question generator (Phase 4C)
│   │   ├── resolution.py            # Resolution detection & escalation evaluator (Phase 4D)
│   │   ├── ticket.py                # Support ticket data model & AI summary generator (Phase 4E)
│   │   ├── ticket_store.py          # Local JSON file storage for support tickets (Phase 4E)
│   │   ├── session.py               # In-memory session & active ticket tracker (Phase 4C/4D/4E)
│   │   ├── test_classifier.py       # Classifier standalone tests (Phase 4A)
│   │   ├── test_integration.py      # End-to-end integration tests (Phase 4B)
│   │   ├── test_followup.py         # Sufficiency unit tests (Phase 4C)
│   │   ├── test_followup_integration.py # Multi-turn follow-up integration tests (Phase 4C)
│   │   ├── test_resolution.py       # Resolution detection unit tests (Phase 4D)
│   │   ├── test_resolution_integration.py # Multi-turn resolution & escalation tests (Phase 4D)
│   │   ├── test_ticket.py           # Ticket creation, storage & priority unit tests (Phase 4E)
│   │   └── test_escalation_integration.py # Multi-turn ticket escalation tests (Phase 4E)
│   ├── llm/
│   │   ├── __init__.py
│   │   └── ollama_client.py         # Async Ollama client with RAG prompt formatting
│   └── rag/
│       ├── __init__.py
│       ├── document_loader.py       # Loads .md files → Document objects (Phase 3B)
│       ├── chunker.py               # Splits Documents → Chunk objects  (Phase 3B)
│       ├── embeddings.py            # Generates vectors via nomic-embed-text (Phase 3C)
│       ├── vector_store.py          # Persistent ChromaDB vector store (Phase 3C)
│       ├── ingest.py                # Ingestion orchestrator (Phase 3C)
│       ├── retriever.py             # Category-aware semantic retriever (Phase 3D/4B)
│       ├── test_ingestion.py        # Ingestion validation script (Phase 3B)
│       ├── test_vector_store.py     # Vector store validation script (Phase 3C)
│       └── test_rag_pipeline.py     # End-to-end RAG pipeline test (Phase 3D)
│
├── knowledge_base/                  # IT support Markdown articles (Phase 3A)
│   ├── vpn_troubleshooting.md
│   ├── password_reset.md
│   ├── network_troubleshooting.md
│   ├── outlook_troubleshooting.md
│   ├── software_installation.md
│   ├── access_issues.md
│   └── common_it_errors.md
│
├── data/                            # (Phase 3C+) ChromaDB store & SQLite DB
│
├── .env                             # Environment variables
├── .gitignore
├── requirements.txt                 # Python dependencies
└── README.md
```

---

## Technology Stack

| Layer      | Technology                         | Purpose                              |
|------------|------------------------------------|--------------------------------------|
| Frontend   | HTML5 · Vanilla CSS · JavaScript   | Chat UI, no frameworks               |
| Backend    | Python 3.11+ · FastAPI · Uvicorn   | REST API, async request handling     |
| LLM Client | httpx (async)                      | HTTP calls to Ollama                 |
| LLM Runtime| **Ollama**                         | Local model server                   |
| LLM Model  | **granite3.2:2b**                  | IT support response generation       |
| AI (P3)    | LangChain · ChromaDB               | Retrieve relevant KB articles        |
| Agent (P4) | LangGraph                          | Multi-step agentic troubleshooting   |
| Storage(P5)| SQLite                             | Ticket & session persistence         |

---

## Prerequisites

- Python 3.11 or higher
- `pip`
- **Ollama** installed and running
- A modern browser (Chrome, Edge, Firefox)

---

## Ollama Setup (Required for Phase 2)

### 1 — Install Ollama

Download and install from **https://ollama.com/download**

### 2 — Verify Ollama is installed

```bash
ollama --version
```

### 3 — Pull the Granite model

```bash
ollama pull granite3.2:2b
```

This downloads the ~1.6 GB model. Only required once.

### 4 — Verify the model is available

```bash
ollama list
```

You should see `granite3.2:2b` in the output.

### 5 — Start the Ollama server

```bash
ollama serve
```

Ollama listens on `http://localhost:11434` by default.
You can verify it is running by visiting: `http://localhost:11434`

> **Note**: On Windows, Ollama may start automatically after installation.
> Check the system tray — if it is already running, you do not need to run `ollama serve` manually.

### 6 — Test Ollama directly (optional)

```bash
ollama run granite3.2:2b "Hello, are you working?"
```

---

## Getting Started

### 1 — Navigate to the project

```bash
cd "AI-Powered IT Support Agent"
```

### 2 — Create and activate a virtual environment

**Windows (PowerShell)**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
python -m venv venv
source venv/bin/activate
```

### 3 — Install backend dependencies

```bash
pip install -r requirements.txt
```

### 4 — Configure environment variables

The `.env` file is already configured with defaults:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=granite3.2:2b
OLLAMA_TIMEOUT=120
```

No changes are needed unless your Ollama server runs on a different port.

### 5 — Start the FastAPI backend

```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

The API is now available at:
- **Base URL**: `http://127.0.0.1:8000`
- **Interactive docs**: `http://127.0.0.1:8000/docs`
- **Health check**: `http://127.0.0.1:8000/api/health`

### 6 — Open the frontend

Double-click `frontend/index.html`, or serve it with Python:

```bash
python -m http.server 5500 --directory frontend
```

Then visit `http://localhost:5500`.

---

## Testing Phase 2

### A — Health check (backend must be running)

```bash
curl http://127.0.0.1:8000/api/health
```

Expected:
```json
{"status":"ok","message":"AI IT Support Agent backend is running.","timestamp":"..."}
```

### B — Chat endpoint with real Granite response

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
     -H "Content-Type: application/json" \
     -d "{\"message\": \"I can't connect to my VPN and I'm getting an authentication error.\"}"
```

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
     -H "Content-Type: application/json" \
     -d "{\"message\": \"My Outlook application keeps crashing.\"}"
```

The `reply` field should contain a **dynamically generated** troubleshooting response from Granite — not a hard-coded string.

### C — Frontend test

1. Open the frontend in your browser.
2. Type: `I can't connect to my VPN and I'm getting an authentication error.`
3. The AI bubble should display a real step-by-step troubleshooting response from Granite.

---

## API Reference

### `GET /api/health`

Returns backend liveness status.

**Response 200**
```json
{
  "status": "ok",
  "message": "AI IT Support Agent backend is running.",
  "timestamp": "2026-08-11T04:10:00Z"
}
```

---

### `POST /api/chat`

Accepts a user message and returns an LLM-generated AI reply.

**Request body**
```json
{ "message": "My computer won't connect to the VPN." }
```

**Response 200**
```json
{
  "reply": "Sure, let's troubleshoot your VPN issue step by step...",
  "timestamp": "2026-08-11T04:10:05Z"
}
```

---

## How the Request Flows (Phase 2)

```
Browser (index.html)
  │  POST /api/chat  { "message": "..." }
  ▼
FastAPI (backend/main.py)
  │  await generate_response(message)
  ▼
ollama_client.py
  │  POST http://localhost:11434/api/chat
  │  { model: "granite3.2:2b", messages: [system + user] }
  ▼
Ollama server
  │  Runs granite3.2:2b inference locally
  ▼
ollama_client.py  ◄── receives { message: { content: "..." } }
  │  returns plain string
  ▼
FastAPI  ◄── returns ChatResponse { reply, timestamp }
  ▼
Browser  ◄── displays AI bubble with Granite's reply
```

---

## Phase 3B — Document Ingestion & Chunking

### Document Ingestion

Knowledge-base Markdown files are loaded from `knowledge_base/` by
`backend/rag/document_loader.py`. Each file is read as UTF-8 text and
wrapped in a `Document` object that carries:

| Field        | Example                        |
|--------------|--------------------------------|
| `source`     | `vpn_troubleshooting.md`       |
| `category`   | `VPN`                          |
| `title`      | `VPN Troubleshooting`          |
| `content`    | full Markdown text             |

The loader is decoupled from ChromaDB and any vector-store concerns.
Original files are **never modified**.

### Chunking

`backend/rag/chunker.py` converts each `Document` into a list of `Chunk`
objects by exploiting the heading hierarchy present in every article:

```
# Document Title          →  provides doc.title
## Major Section          →  one chunk per section (or intro text before steps)
### Step N — Description  →  one chunk per step, prefixed with its parent ## heading
```

Chunks that exceed `MAX_CHUNK_CHARS` (default 1 500) are split further at
paragraph → sentence → character boundaries, with `OVERLAP_CHARS` (default
150) of overlap at each boundary to preserve context continuity.

Every chunk carries full metadata:

```json
{
  "source":    "vpn_troubleshooting.md",
  "category":  "VPN",
  "title":     "VPN Troubleshooting",
  "section":   "Troubleshooting Steps",
  "step":      "Step 3 — Restart the VPN Client",
  "chunk_id":  "vpn_troubleshooting_005",
  "sub_index": 0
}
```

### Running the Ingestion Test

```bash
# Activate your virtual environment first, then:
python -m backend.rag.test_ingestion
```

Expected output:
- 8 documents loaded (7 articles + README placeholder).
- 60+ meaningful chunks produced.
- Every chunk validated for complete metadata.
- Sample chunk previews printed to the console.

### What Comes Next (Phase 3D)

The stored chunks and their embeddings will be retrieved at query time
and injected as context into the Granite LLM prompt, giving the chatbot
grounded, document-backed answers.

---

## Phase 3C — Embeddings & ChromaDB Vector Store

### What are embeddings?

An **embedding** is a numerical vector that represents the semantic meaning of
a text passage. Two texts with similar meanings produce vectors that are close
together in vector space — even if they use completely different words. This
enables semantic search: finding *relevant* documents, not just keyword matches.

### Why a separate embedding model?

| Model              | Role               | Reason                                      |
|--------------------|--------------------|---------------------------------------------|
| `granite3.2:2b`    | Text generation    | Generates conversational IT support answers |
| `nomic-embed-text` | Semantic embedding | Converts text to 768-dim retrieval vectors  |

A dedicated embedding model is trained specifically for semantic similarity
tasks and produces significantly better retrieval results than a chat model.

### What does ChromaDB do?

ChromaDB is a **local, persistent vector database**. It stores:
- The embedding vector for each knowledge-base chunk.
- The original chunk text (returned with search results).
- The chunk metadata (source file, category, section, step, chunk_id).

ChromaDB uses an HNSW index with **cosine similarity** to find the
chunks most semantically similar to any given query vector.

### Where is ChromaDB data stored?

```
data/chroma/         ← persistent on-disk index (gitignored)
```

The directory is created automatically on first ingestion and persists
across restarts — you only need to re-run ingestion when the KB changes.

### Ingestion pipeline

```
knowledge_base/*.md  (README.md excluded)
      ↓
document_loader.py   →  7 Document objects
      ↓
chunker.py           →  ~80-100 Chunk objects
      ↓
embeddings.py        →  768-dim vectors via nomic-embed-text
      ↓
vector_store.py      →  ChromaDB upsert (idempotent)
      ↓
data/chroma/         →  persistent HNSW index
```

### How semantic search works

1. User query is embedded: `embed_query("VPN auth error")` → 768-dim vector.
2. ChromaDB finds the N chunks with the smallest cosine distance.
3. Top chunks are returned with text + metadata.
4. Phase 3D will inject these chunks into the Granite LLM prompt.

### Setup — install the embedding model

```bash
# Pull embedding model (one-time, ~274 MB)
ollama pull nomic-embed-text

# Confirm it is available
ollama list
```

### Run the ingestion + search test

```bash
# Activate venv first, then:
python -m backend.rag.test_vector_store
```

This runs the full pipeline and executes 3 semantic search tests:
- `"My VPN is showing an authentication error"` → expects VPN chunks
- `"I forgot my company password and can't log in"` → expects Password chunks
- `"Outlook keeps crashing every time I open it"` → expects Outlook chunks

---

## Phase 3D — RAG-Augmented Chat Architecture

### What is RAG?
**Retrieval-Augmented Generation (RAG)** enhances large language models by retrieving relevant factual documents from a private knowledge base and injecting them into the model's prompt before generating an answer. This prevents hallucinations, ensures organizational accuracy, and keeps responses grounded in official IT policies.

### End-to-End Request Flow

```
User Question (e.g. "I can't connect to my VPN")
      │
      ▼
Frontend (index.html / app.js)
      │  POST /api/chat {"message": "..."}
      ▼
FastAPI Backend (backend/main.py)
      │
      ├──► RAG Retriever (backend/rag/retriever.py)
      │      │
      │      ├── 1. Query Embedding via Ollama (nomic-embed-text)
      │      │      → 768-dimensional vector
      │      │
      │      └── 2. ChromaDB Semantic Search (data/chroma/)
      │             → Top 3 relevant chunks (e.g. vpn_troubleshooting.md)
      │
      ├──► Context Builder
      │      → Assembles excerpt headers, sections, steps, and content
      │
      ▼
Ollama Client (backend/llm/ollama_client.py)
      │  Prompt = System Instructions + Knowledge Context + User Question
      ▼
Granite 3.2 2B (Local LLM)
      │  Generates grounded, step-by-step troubleshooting response
      ▼
FastAPI Response {"reply": "...", "sources": [...]}
      ▼
Frontend Chat UI (displays AI message bubble)
```

### Performance & Relevance Optimizations
- **Relevance Guard (`RAG_MIN_SIMILARITY: 0.80`)**: Evaluates query similarity against the knowledge base. Out-of-scope queries (e.g. "What is the history of the internet?") are intercepted immediately with a polite scope explanation, avoiding LLM hallucinations and saving inference compute.
- **Token Cap (`num_predict: 400`)**: Hard limits generation length to eliminate slow, sprawling text loops.
- **Low Temperature (`temperature: 0.2`)**: Encourages direct, deterministic, and factual step generation.
- **Targeted Prompting (4–6 Steps)**: Instructs Granite to deliver concise, numbered troubleshooting actions instead of dumping verbatim text.
- **Granular Timing Instrumentation**: Backend logs measure exact milliseconds for query embedding, ChromaDB search, and Ollama generation.

### Running Phase 3D Tests

**1. Test Retriever Standalone (Embedding + ChromaDB Top-K Search):**
```bash
python -m backend.rag.test_retriever
```

**2. Test End-to-End RAG Pipeline (Retriever + ChromaDB + Context + Granite 3.2 2B):**
```bash
python -m backend.rag.test_rag_pipeline
```

**3. Run the Full Application:**
```powershell
# Start FastAPI backend
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

# Open frontend in your browser
python -m http.server 5500 --directory frontend
# Visit http://localhost:5500
```

---

## Current Limitations

- No multi-step agentic troubleshooting (Phase 4).
- No ticket creation or conversation history persistence (Phase 5).
- Each chat message is stateless — conversation history is not yet chained across multiple turns.

---

## Planned Future Phases

| Phase  | Feature                                              |
|--------|------------------------------------------------------|
| **4**  | LangGraph agent — multi-step troubleshooting         |
| **5**  | SQLite tickets — persist conversations & issues      |
| **6**  | Auth & multi-user session management                 |
| **7**  | Production hardening, Docker, CI/CD                  |

---

## License

MIT © 2026 — AI IT Support Agent Project

