import os
import sys
import uuid
import hashlib
import shutil
from datetime import datetime
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.pipeline.processor import process_document
from src.vector_store.store import add_chunks_to_store, delete_collection, collection_exists
from src.agent.rag_agent import ask

UPLOAD_DIR = "data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = FastAPI(
    title="Self-Healing RAG API",
    description="RAG system with critic agent and query reformulation",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory stores
documents = {}
chat_sessions = {}

class ChatRequest(BaseModel):
    question: str
    document_id: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    confidence_score: float
    critique_passed: bool
    critique_reasoning: str
    sources: List[dict]
    retry_count: int
    session_id: str
    status: str

@app.get("/")
def root():
    return {"message": "Self-Healing RAG API", "status": "running", "version": "1.0.0"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/documents/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    # Validate file type
    allowed = [".pdf", ".txt", ".md", ".log"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"File type {ext} not supported. Use: {allowed}")

    # Save file
    doc_id = str(uuid.uuid4())[:8]
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id}_{file.filename}")

    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # Store document info
    documents[doc_id] = {
        "doc_id": doc_id,
        "filename": file.filename,
        "file_path": file_path,
        "status": "processing",
        "uploaded_at": datetime.now().isoformat(),
        "chunks": 0,
        "collection_name": f"doc_{doc_id}"
    }

    # Process in background
    background_tasks.add_task(process_document_task, doc_id, file_path)

    return {
        "doc_id": doc_id,
        "filename": file.filename,
        "status": "processing",
        "message": "Document uploaded and processing started"
    }

async def process_document_task(doc_id: str, file_path: str):
    try:
        loop = asyncio.get_event_loop()
        doc_result = await loop.run_in_executor(None, process_document, file_path)

        collection_name = documents[doc_id]["collection_name"]
        await loop.run_in_executor(
            None,
            add_chunks_to_store,
            collection_name,
            doc_result["chunks"],
            doc_id,
            doc_result["filename"]
        )

        documents[doc_id]["status"] = "ready"
        documents[doc_id]["chunks"] = doc_result["total_chunks"]
        documents[doc_id]["characters"] = doc_result["total_characters"]

    except Exception as e:
        documents[doc_id]["status"] = "failed"
        documents[doc_id]["error"] = str(e)

@app.get("/documents")
def list_documents():
    return list(documents.values())

@app.get("/documents/{doc_id}")
def get_document(doc_id: str):
    if doc_id not in documents:
        raise HTTPException(status_code=404, detail="Document not found")
    return documents[doc_id]

@app.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    if doc_id not in documents:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = documents[doc_id]
    delete_collection(doc["collection_name"])

    if os.path.exists(doc["file_path"]):
        os.remove(doc["file_path"])

    del documents[doc_id]
    return {"message": f"Document {doc_id} deleted"}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if request.document_id not in documents:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = documents[request.document_id]
    if doc["status"] != "ready":
        raise HTTPException(status_code=400, detail=f"Document is not ready yet. Status: {doc['status']}")

    # Get or create session
    session_id = request.session_id or str(uuid.uuid4())[:8]
    if session_id not in chat_sessions:
        chat_sessions[session_id] = []

    chat_history = chat_sessions[session_id]

    # Run RAG agent
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        ask,
        request.question,
        doc["collection_name"],
        chat_history
    )

    # Update chat history
    chat_sessions[session_id].append({"role": "user", "content": request.question})
    chat_sessions[session_id].append({"role": "assistant", "content": result["final_answer"]})

    return ChatResponse(
        answer=result["final_answer"],
        confidence_score=result["confidence_score"],
        critique_passed=result["critique_passed"],
        critique_reasoning=result["critique_reasoning"],
        sources=result["sources"],
        retry_count=result["retry_count"],
        session_id=session_id,
        status=result["status"]
    )

@app.get("/chat/{session_id}/history")
def get_chat_history(session_id: str):
    if session_id not in chat_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "history": chat_sessions[session_id]}

@app.delete("/chat/{session_id}")
def clear_session(session_id: str):
    if session_id in chat_sessions:
        del chat_sessions[session_id]
    return {"message": "Session cleared"}