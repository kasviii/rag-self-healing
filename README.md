# 🧠 Self-Healing RAG Pipeline

![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-latest-green)
![LangGraph](https://img.shields.io/badge/LangGraph-agentic-purple)
![Groq](https://img.shields.io/badge/Groq-Llama3.3-orange)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector_store-red)

A production-grade Retrieval-Augmented Generation system that **critiques its own output and self-heals**. Unlike standard RAG pipelines, this system uses a LangGraph critic agent to detect hallucinations and reformulate queries when answers aren't grounded in the source documents.

---

## ✨ What Makes This Different

Standard RAG: `retrieve → generate → return`

This system: `retrieve → generate → critique → reformulate → retry → return`

The critic agent evaluates every answer asking:
- Is this answer actually supported by the retrieved chunks?
- Did the model hallucinate anything not in the documents?
- Is the answer specific enough to be useful?

If the answer fails critique — the query is automatically reformulated and retried (max 2 times). If it still fails, the system gracefully responds with "I don't have enough information" instead of hallucinating.

---

## 🏗️ Architecture
User uploads PDF/TXT
│
▼
Document Processing Pipeline
PyMuPDF → Text chunking → Embeddings → ChromaDB
│
▼
LangGraph Self-Healing Agent
┌──────────────────────────────────┐
│ 1. Retrieve                      │
│    Top-K chunks from ChromaDB    │
│           │                      │
│ 2. Generate                      │
│    Groq Llama 3.3 70B            │
│           │                      │
│ 3. Critique                      │
│    Hallucination check           │
│    Grounding verification        │
│           │                      │
│ 4a. PASS → return answer         │
│ 4b. FAIL → reformulate query     │
│           → retry (max 2x)       │
│ 4c. MAX RETRIES → graceful       │
│           fallback               │
└──────────────────────────────────┘
│
▼
React Frontend
Chat UI + confidence scores + sources

---

## ✨ Features

- 🧠 **Critic agent** — evaluates every answer for hallucination
- 🔄 **Query reformulation** — rewrites the question if retrieval fails
- 📊 **Confidence scoring** — shows how confident the answer is (0-100%)
- 📎 **Source transparency** — shows which document chunks were used
- ⚠️ **Graceful fallback** — says "I don't know" instead of making things up
- 💬 **Session memory** — remembers conversation context
- 📄 **PDF + TXT support** — drag and drop document upload
- 🐳 **Dockerized** — one command to run everything
- 🔌 **REST API** — full FastAPI backend with Swagger docs

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Agent Orchestration | LangGraph |
| LLM | Llama 3.3 70B via Groq |
| Embeddings | sentence-transformers (local) |
| Vector Store | ChromaDB (local, persistent) |
| PDF Parsing | PyMuPDF |
| Backend | FastAPI + Uvicorn |
| Frontend | React + Vite |
| Containerization | Docker Compose |
| Testing | Pytest |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11
- Node.js 20+
- Docker Desktop
- Groq API Key (free at https://console.groq.com)

### 1. Clone
```bash
git clone https://github.com/kasviii/rag-self-healing.git
cd rag-self-healing
```

### 2. Configure
```bash
cp .env.example .env
# Add your GROQ_API_KEY to .env
```

### 3. Run with Docker
```bash
docker-compose up --build
```

- Frontend: http://localhost:5173
- API Docs: http://localhost:8000/docs

### 4. Run Locally

**Backend:**
```bash
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn src.api.main:app --reload --reload-dir src --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Health check |
| POST | `/documents/upload` | Upload a document |
| GET | `/documents` | List all documents |
| GET | `/documents/{id}` | Get document info |
| DELETE | `/documents/{id}` | Delete document |
| POST | `/chat` | Ask a question |
| GET | `/chat/{session_id}/history` | Get chat history |
| DELETE | `/chat/{session_id}` | Clear session |

---

## 🧠 Agent Design

### LangGraph Graph
retrieve → generate → critique
│
┌───────────┴───────────┐
passed                  failed
│                       │
finalize            retry_count < 2?
│         │
reformulate  fallback
│
retrieve (retry)

### Critique Criteria
The critic evaluates each answer on:
1. **Grounding** — is every claim supported by retrieved chunks?
2. **Relevance** — does the answer actually address the question?
3. **Specificity** — is the answer detailed enough to be useful?

### Confidence Scores
- 🟢 80%+ — high confidence, well grounded
- 🟡 50-79% — moderate confidence, some uncertainty
- 🔴 <50% — low confidence, answer may be incomplete

---

## 📁 Project Structure
rag-self-healing/
├── src/
│   ├── agent/
│   │   └── rag_agent.py       # LangGraph self-healing agent
│   ├── api/
│   │   └── main.py            # FastAPI backend
│   ├── pipeline/
│   │   └── processor.py       # PDF/text processing
│   └── vector_store/
│       └── store.py           # ChromaDB operations
├── frontend/
│   └── src/
│       └── App.jsx            # React chat UI
├── tests/
│   └── test_api.py
├── data/                      # uploads + chroma_db (gitignored)
├── docker-compose.yml
├── dockerfile
├── dockerfile.frontend
├── requirements.txt
└── README.md

---

## ⚠️ Limitations

- In-memory document store — lost on restart (Redis planned)
- ChromaDB stored locally — not shared across containers without volume
- Groq free tier has rate limits
- Large PDFs may take time to process

## 🔮 Roadmap

- [ ] Redis for persistent document metadata
- [ ] Multi-document chat (ask across multiple docs)
- [ ] Streaming responses via WebSocket
- [ ] Re-ranking retrieved chunks
- [ ] Evaluation metrics (RAGAS)
- [ ] Authentication

---

## 🤖 AI Tools Used

Claude (Anthropic) assisted with architecture design, agent logic, and documentation. All pipeline implementation, API integration, and frontend were built and verified manually.

---

## 📄 License

MIT License