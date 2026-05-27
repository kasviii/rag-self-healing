import os
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from typing import List, Dict
import hashlib

# Initialize embedding model (runs locally, no API needed)
print("Loading embedding model...")
EMBEDDING_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
print("✅ Embedding model loaded!")

# Initialize ChromaDB
CHROMA_PATH = "data/chroma_db"
os.makedirs(CHROMA_PATH, exist_ok=True)

client = chromadb.PersistentClient(path=CHROMA_PATH)

def get_or_create_collection(collection_name: str):
    """Get or create a ChromaDB collection."""
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )

def embed_texts(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a list of texts."""
    embeddings = EMBEDDING_MODEL.encode(texts, show_progress_bar=False)
    return embeddings.tolist()

def add_chunks_to_store(
    collection_name: str,
    chunks: List[Dict],
    document_id: str,
    filename: str
) -> int:
    """Add document chunks to the vector store."""
    collection = get_or_create_collection(collection_name)

    texts = [chunk["text"] for chunk in chunks]
    embeddings = embed_texts(texts)

    ids = [f"{document_id}_{chunk['id']}" for chunk in chunks]
    metadatas = [
        {
            "document_id": document_id,
            "filename": filename,
            "chunk_id": chunk["id"],
            "word_count": chunk["word_count"]
        }
        for chunk in chunks
    ]

    # Add in batches of 100
    batch_size = 100
    for i in range(0, len(texts), batch_size):
        collection.add(
            ids=ids[i:i+batch_size],
            embeddings=embeddings[i:i+batch_size],
            documents=texts[i:i+batch_size],
            metadatas=metadatas[i:i+batch_size]
        )

    print(f"✅ Added {len(texts)} chunks to collection '{collection_name}'")
    return len(texts)

def search(
    collection_name: str,
    query: str,
    top_k: int = 5
) -> List[Dict]:
    """Search for relevant chunks."""
    collection = get_or_create_collection(collection_name)
    query_embedding = embed_texts([query])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    chunks = []
    for i in range(len(results["documents"][0])):
        chunks.append({
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
            "relevance_score": 1 - results["distances"][0][i]
        })

    return chunks

def delete_collection(collection_name: str):
    """Delete a collection."""
    try:
        client.delete_collection(collection_name)
        return True
    except Exception:
        return False

def collection_exists(collection_name: str) -> bool:
    """Check if a collection exists."""
    try:
        client.get_collection(collection_name)
        return True
    except Exception:
        return False

if __name__ == "__main__":
    # Test the vector store
    test_chunks = [
        {"id": "chunk_0", "text": "AI is intelligence demonstrated by machines", "word_count": 7},
        {"id": "chunk_1", "text": "Machine learning enables systems to learn from data", "word_count": 8},
        {"id": "chunk_2", "text": "Deep learning uses neural networks with many layers", "word_count": 8},
        {"id": "chunk_3", "text": "RAG combines retrieval with language model generation", "word_count": 7},
    ]

    add_chunks_to_store("test_collection", test_chunks, "doc_001", "test.txt")

    results = search("test_collection", "how does machine learning work?", top_k=2)
    print(f"\n🔍 Search results for 'how does machine learning work?':")
    for r in results:
        print(f"  Score: {r['relevance_score']:.3f} | {r['text'][:80]}")

    delete_collection("test_collection")
    print("\n✅ Vector store test complete!")