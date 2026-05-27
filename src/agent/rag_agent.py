import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv
from groq import Groq
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Optional
import json

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "llama-3.3-70b-versatile"

# ── State ──────────────────────────────────────────────────────────────────
class RAGState(TypedDict):
    # Input
    question: str
    collection_name: str
    chat_history: List[dict]

    # Retrieval
    retrieved_chunks: List[dict]
    reformulated_query: Optional[str]

    # Generation
    answer: str
    sources: List[dict]

    # Critique
    critique_passed: bool
    critique_reasoning: str
    confidence_score: float

    # Control
    retry_count: int
    max_retries: int
    final_answer: str
    status: str

# ── LLM helper ─────────────────────────────────────────────────────────────
def llm(messages: list, temperature: float = 0.2) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=1024
    )
    return response.choices[0].message.content.strip()

# ── Node 1: Retrieve ────────────────────────────────────────────────────────
def retrieve(state: RAGState) -> RAGState:
    from src.vector_store.store import search

    query = state.get("reformulated_query") or state["question"]
    print(f"🔍 Retrieving chunks for: '{query[:60]}...' " if len(query) > 60 else f"🔍 Retrieving chunks for: '{query}'")

    chunks = search(state["collection_name"], query, top_k=5)
    state["retrieved_chunks"] = chunks
    state["status"] = "retrieved"

    print(f"  Found {len(chunks)} chunks (top score: {chunks[0]['relevance_score']:.3f})" if chunks else "  No chunks found")
    return state

# ── Node 2: Generate ────────────────────────────────────────────────────────
def generate(state: RAGState) -> RAGState:
    print("💬 Generating answer...")
    state["status"] = "generating"

    chunks = state["retrieved_chunks"]

    if not chunks:
        state["answer"] = "I don't have enough information to answer this question."
        state["sources"] = []
        return state

    # Build context from chunks
    context = "\n\n".join([
        f"[Source {i+1}] {chunk['text']}"
        for i, chunk in enumerate(chunks)
    ])

    # Build chat history context
    history_text = ""
    if state.get("chat_history"):
        history_text = "\n".join([
            f"{msg['role'].upper()}: {msg['content']}"
            for msg in state["chat_history"][-4:]  # last 4 messages
        ])

    prompt = f"""You are a helpful assistant that answers questions based ONLY on the provided context.

{"CONVERSATION HISTORY:" + chr(10) + history_text + chr(10) if history_text else ""}

CONTEXT FROM DOCUMENTS:
{context}

QUESTION: {state["question"]}

Instructions:
- Answer based ONLY on the context above
- If the context doesn't contain enough information, say so clearly
- Be specific and cite which source you're drawing from
- Do not make up information not present in the context

ANSWER:"""

    answer = llm([{"role": "user", "content": prompt}])
    state["answer"] = answer
    state["sources"] = [
        {
            "text": chunk["text"][:200],
            "filename": chunk["metadata"].get("filename", "unknown"),
            "relevance_score": round(chunk["relevance_score"], 3)
        }
        for chunk in chunks[:3]
    ]
    print(f"  Generated answer ({len(answer)} chars)")
    return state

# ── Node 3: Critique ────────────────────────────────────────────────────────
def critique(state: RAGState) -> RAGState:
    print("🧐 Critiquing answer...")
    state["status"] = "critiquing"

    chunks = state["retrieved_chunks"]
    context = "\n\n".join([chunk["text"] for chunk in chunks[:3]])

    prompt = f"""You are a strict fact-checker. Evaluate if the answer is properly grounded in the context.

CONTEXT:
{context}

QUESTION: {state["question"]}

ANSWER: {state["answer"]}

Evaluate the answer on these criteria:
1. Is the answer supported by the context? (not hallucinated)
2. Does the answer actually address the question?
3. Is the answer specific enough (not too vague)?

Respond ONLY in JSON:
{{
  "passed": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation",
  "issues": ["list of issues if any"]
}}"""

    response = llm([{"role": "user", "content": prompt}])

    try:
        clean = response.strip()
        if "```" in clean:
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        data = json.loads(clean)
        state["critique_passed"] = data.get("passed", False)
        state["confidence_score"] = data.get("confidence", 0.5)
        state["critique_reasoning"] = data.get("reasoning", "")
        print(f"  Critique: {'✅ PASSED' if state['critique_passed'] else '❌ FAILED'} (confidence: {state['confidence_score']:.2f})")
    except Exception as e:
        print(f"  Critique parse error: {e}, defaulting to pass")
        state["critique_passed"] = True
        state["confidence_score"] = 0.5
        state["critique_reasoning"] = "Could not parse critique"

    return state

# ── Node 4: Reformulate ─────────────────────────────────────────────────────
def reformulate(state: RAGState) -> RAGState:
    print("🔄 Reformulating query...")
    state["status"] = "reformulating"

    prompt = f"""The following question failed to get a good answer from the document search.
Reformulate it to be more specific and likely to find relevant information.

Original question: {state["question"]}
Why it failed: {state["critique_reasoning"]}

Write ONLY the reformulated question, nothing else:"""

    reformulated = llm([{"role": "user", "content": prompt}])
    state["reformulated_query"] = reformulated
    state["retry_count"] = state.get("retry_count", 0) + 1
    print(f"  Reformulated: '{reformulated[:80]}'")
    return state

# ── Node 5: Finalize ────────────────────────────────────────────────────────
def finalize(state: RAGState) -> RAGState:
    state["final_answer"] = state["answer"]
    state["status"] = "complete"
    print(f"✅ Final answer ready (confidence: {state['confidence_score']:.2f})")
    return state

# ── Node 6: Graceful fallback ───────────────────────────────────────────────
def fallback(state: RAGState) -> RAGState:
    state["final_answer"] = (
        "I was unable to find a well-grounded answer to your question in the provided documents. "
        "The documents may not contain relevant information about this topic. "
        "Please try rephrasing your question or uploading more relevant documents."
    )
    state["confidence_score"] = 0.0
    state["status"] = "fallback"
    print("⚠️  Fallback response triggered")
    return state

# ── Routing ─────────────────────────────────────────────────────────────────
def route_after_critique(state: RAGState) -> str:
    if state["critique_passed"]:
        return "finalize"
    if state.get("retry_count", 0) >= state.get("max_retries", 2):
        return "fallback"
    return "reformulate"

# ── Build graph ─────────────────────────────────────────────────────────────
def build_rag_graph():
    graph = StateGraph(RAGState)

    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_node("critique", critique)
    graph.add_node("reformulate", reformulate)
    graph.add_node("finalize", finalize)
    graph.add_node("fallback", fallback)

    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "critique")
    graph.add_conditional_edges(
        "critique",
        route_after_critique,
        {
            "finalize": "finalize",
            "reformulate": "reformulate",
            "fallback": "fallback"
        }
    )
    graph.add_edge("reformulate", "retrieve")
    graph.add_edge("finalize", END)
    graph.add_edge("fallback", END)

    return graph.compile()

# ── Run ─────────────────────────────────────────────────────────────────────
def ask(question: str, collection_name: str, chat_history: list = []) -> dict:
    graph = build_rag_graph()
    initial_state = RAGState(
        question=question,
        collection_name=collection_name,
        chat_history=chat_history,
        retrieved_chunks=[],
        reformulated_query=None,
        answer="",
        sources=[],
        critique_passed=False,
        critique_reasoning="",
        confidence_score=0.0,
        retry_count=0,
        max_retries=2,
        final_answer="",
        status="starting"
    )
    result = graph.invoke(initial_state)
    return result

if __name__ == "__main__":
    from src.pipeline.processor import process_document
    from src.vector_store.store import add_chunks_to_store, delete_collection
    import hashlib

    # Process test document
    doc = process_document("data/test.txt")
    doc_id = hashlib.md5(doc["filename"].encode()).hexdigest()[:8]
    add_chunks_to_store("test_rag", doc["chunks"], doc_id, doc["filename"])

    # Ask a question
    print("\n" + "="*60)
    result = ask("What is machine learning?", "test_rag")
    print("\n📝 ANSWER:")
    print(result["final_answer"])
    print(f"\n📊 Confidence: {result['confidence_score']:.2f}")
    print(f"🔄 Retries: {result['retry_count']}")

    delete_collection("test_rag")