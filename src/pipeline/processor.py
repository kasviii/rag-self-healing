import os
import hashlib
from pathlib import Path
import fitz  # PyMuPDF
from typing import List, Dict

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF file."""
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text

def extract_text_from_txt(file_path: str) -> str:
    """Extract text from a text file."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def extract_text(file_path: str) -> str:
    """Extract text from any supported file."""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".txt", ".md", ".log"]:
        return extract_text_from_txt(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[Dict]:
    """Split text into overlapping chunks."""
    words = text.split()
    chunks = []
    i = 0
    chunk_id = 0

    while i < len(words):
        chunk_words = words[i:i + chunk_size]
        chunk_text = " ".join(chunk_words)

        if len(chunk_text.strip()) > 50:  # skip tiny chunks
            chunks.append({
                "id": f"chunk_{chunk_id}",
                "text": chunk_text,
                "start_word": i,
                "end_word": i + len(chunk_words),
                "word_count": len(chunk_words)
            })
            chunk_id += 1

        i += chunk_size - overlap

    return chunks

def get_file_hash(file_path: str) -> str:
    """Get MD5 hash of a file for deduplication."""
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

def process_document(file_path: str) -> Dict:
    """Full pipeline: extract → chunk → return."""
    print(f"📄 Processing: {file_path}")

    text = extract_text(file_path)
    print(f"  Extracted {len(text)} characters")

    chunks = chunk_text(text)
    print(f"  Created {len(chunks)} chunks")

    file_hash = get_file_hash(file_path)
    filename = Path(file_path).name

    return {
        "filename": filename,
        "file_hash": file_hash,
        "file_path": file_path,
        "total_characters": len(text),
        "total_chunks": len(chunks),
        "chunks": chunks
    }

if __name__ == "__main__":
    # Test with a sample text file
    test_file = "data/test.txt"
    os.makedirs("data", exist_ok=True)

    with open(test_file, "w") as f:
        f.write("""
        Artificial intelligence (AI) is intelligence demonstrated by machines.
        Machine learning is a subset of AI that enables systems to learn from data.
        Deep learning uses neural networks with many layers to learn representations.
        Natural language processing (NLP) allows computers to understand human language.
        Large language models like GPT and Llama are trained on massive text datasets.
        These models can generate text, answer questions, and perform many other tasks.
        Retrieval augmented generation combines search with language model generation.
        Vector databases store embeddings for efficient semantic search operations.
        """ * 20)

    result = process_document(test_file)
    print(f"\n✅ Processed: {result['filename']}")
    print(f"   Chunks: {result['total_chunks']}")
    print(f"   First chunk: {result['chunks'][0]['text'][:100]}...")