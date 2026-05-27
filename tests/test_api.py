import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Mock heavy dependencies before importing app
mock_embedding_model = MagicMock()
mock_embedding_model.encode.return_value = [[0.1] * 384]

with patch("sentence_transformers.SentenceTransformer", return_value=mock_embedding_model), \
     patch("chromadb.PersistentClient"):
    from src.api.main import app

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_list_documents_empty():
    response = client.get("/documents")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_document_not_found():
    response = client.get("/documents/nonexistent")
    assert response.status_code == 404

def test_delete_document_not_found():
    response = client.delete("/documents/nonexistent")
    assert response.status_code == 404

def test_chat_document_not_found():
    response = client.post("/chat", json={
        "question": "What is this?",
        "document_id": "nonexistent"
    })
    assert response.status_code == 404

def test_chat_history_not_found():
    response = client.get("/chat/nonexistent/history")
    assert response.status_code == 404

def test_clear_session_not_found():
    response = client.delete("/chat/nonexistent")
    assert response.status_code == 200