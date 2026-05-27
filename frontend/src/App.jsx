import { useState, useRef, useEffect } from "react";
import { useDropzone } from "react-dropzone";
import axios from "axios";
import ReactMarkdown from "react-markdown";

const API = "http://localhost:8000";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    fetchDocuments();
  }, []);

  const fetchDocuments = async () => {
    try {
      const res = await axios.get(`${API}/documents`);
      setDocuments(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: { "application/pdf": [".pdf"], "text/plain": [".txt", ".md", ".log"] },
    maxFiles: 1,
    onDrop: async (files) => {
      if (!files.length) return;
      setUploading(true);
      const formData = new FormData();
      formData.append("file", files[0]);
      try {
        const res = await axios.post(`${API}/documents/upload`, formData);
        const docId = res.data.doc_id;

        // Poll until ready
        let attempts = 0;
        const poll = setInterval(async () => {
          attempts++;
          const doc = await axios.get(`${API}/documents/${docId}`);
          if (doc.data.status === "ready") {
            clearInterval(poll);
            setUploading(false);
            fetchDocuments();
            setSelectedDoc(doc.data);
            setMessages([]);
            setSessionId(null);
          } else if (doc.data.status === "failed" || attempts > 30) {
            clearInterval(poll);
            setUploading(false);
            alert("Document processing failed");
          }
        }, 2000);
      } catch (err) {
        setUploading(false);
        alert("Upload failed");
      }
    }
  });

  const sendMessage = async () => {
    if (!input.trim() || !selectedDoc || loading) return;
    const question = input.trim();
    setInput("");
    setLoading(true);

    setMessages(m => [...m, { role: "user", content: question }]);

    try {
      const res = await axios.post(`${API}/chat`, {
        question,
        document_id: selectedDoc.doc_id,
        session_id: sessionId
      });

      if (!sessionId) setSessionId(res.data.session_id);

      setMessages(m => [...m, {
        role: "assistant",
        content: res.data.answer,
        confidence: res.data.confidence_score,
        critique_passed: res.data.critique_passed,
        critique_reasoning: res.data.critique_reasoning,
        sources: res.data.sources,
        retry_count: res.data.retry_count,
        status: res.data.status
      }]);
    } catch (err) {
      setMessages(m => [...m, { role: "error", content: "Failed to get response" }]);
    }
    setLoading(false);
  };

  const deleteDoc = async (docId, e) => {
    e.stopPropagation();
    await axios.delete(`${API}/documents/${docId}`);
    if (selectedDoc?.doc_id === docId) {
      setSelectedDoc(null);
      setMessages([]);
    }
    fetchDocuments();
  };

  const confidenceColor = (score) => {
    if (score >= 0.8) return "#10B981";
    if (score >= 0.5) return "#F59E0B";
    return "#EF4444";
  };

  return (
    <div style={{ height: "100vh", display: "flex", flexDirection: "column", background: "#0A0A0F", color: "#E8E8E8", fontFamily: "'DM Sans', sans-serif" }}>
      <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500&family=DM+Serif+Display:ital@0;1&display=swap" rel="stylesheet" />

      {/* Header */}
      <header style={{ borderBottom: "1px solid #1A1A2E", padding: "1rem 1.5rem", display: "flex", alignItems: "center", gap: "0.75rem", flexShrink: 0 }}>
        <div style={{ width: 28, height: 28, borderRadius: "50%", background: "linear-gradient(135deg, #6366F1, #8B5CF6)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 14 }}>🧠</div>
        <span style={{ fontFamily: "'DM Serif Display', serif", fontSize: "1.2rem", color: "#fff" }}>RAG</span>
        <span style={{ fontSize: "0.7rem", background: "#1A1A2E", color: "#6366F1", padding: "0.2rem 0.5rem", borderRadius: 4, letterSpacing: "0.08em" }}>SELF-HEALING</span>
        <span style={{ marginLeft: "auto", fontSize: "0.75rem", color: "#444" }}>Powered by LangGraph + Groq</span>
      </header>

      <div style={{ flex: 1, display: "flex", overflow: "hidden" }}>

        {/* Sidebar */}
        <div style={{ width: 260, borderRight: "1px solid #1A1A2E", display: "flex", flexDirection: "column", flexShrink: 0 }}>

          {/* Upload */}
          <div style={{ padding: "1rem" }}>
            <div {...getRootProps()} style={{
              border: `2px dashed ${isDragActive ? "#6366F1" : "#2A2A3E"}`,
              borderRadius: 8, padding: "1.25rem", textAlign: "center", cursor: "pointer",
              background: isDragActive ? "rgba(99,102,241,0.05)" : "transparent",
              transition: "all 0.2s"
            }}>
              <input {...getInputProps()} />
              {uploading ? (
                <div>
                  <div style={{ fontSize: "1.2rem", marginBottom: "0.5rem" }}>⏳</div>
                  <p style={{ fontSize: "0.8rem", color: "#6366F1", margin: 0 }}>Processing...</p>
                </div>
              ) : (
                <div>
                  <div style={{ fontSize: "1.2rem", marginBottom: "0.5rem" }}>📄</div>
                  <p style={{ fontSize: "0.78rem", color: "#666", margin: 0 }}>
                    {isDragActive ? "Drop here!" : "Drop PDF or TXT\nor click to upload"}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Documents list */}
          <div style={{ flex: 1, overflow: "auto", padding: "0 1rem" }}>
            <p style={{ fontSize: "0.68rem", letterSpacing: "0.1em", textTransform: "uppercase", color: "#444", marginBottom: "0.5rem" }}>
              Documents ({documents.length})
            </p>
            {documents.map(doc => (
              <div key={doc.doc_id}
                onClick={() => { setSelectedDoc(doc); setMessages([]); setSessionId(null); }}
                style={{
                  padding: "0.75rem", borderRadius: 6, marginBottom: "0.4rem", cursor: "pointer",
                  background: selectedDoc?.doc_id === doc.doc_id ? "#1A1A2E" : "transparent",
                  border: `1px solid ${selectedDoc?.doc_id === doc.doc_id ? "#6366F1" : "transparent"}`,
                  transition: "all 0.15s"
                }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                  <p style={{ margin: 0, fontSize: "0.82rem", color: "#E8E8E8", lineHeight: 1.3, wordBreak: "break-all" }}>
                    {doc.filename}
                  </p>
                  <button onClick={(e) => deleteDoc(doc.doc_id, e)}
                    style={{ background: "none", border: "none", color: "#444", cursor: "pointer", fontSize: "0.8rem", flexShrink: 0, marginLeft: "0.5rem" }}>
                    ✕
                  </button>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.4rem", alignItems: "center" }}>
                  <span style={{ fontSize: "0.65rem", color: doc.status === "ready" ? "#10B981" : "#F59E0B" }}>
                    ● {doc.status}
                  </span>
                  {doc.chunks && <span style={{ fontSize: "0.65rem", color: "#444" }}>{doc.chunks} chunks</span>}
                </div>
              </div>
            ))}
            {documents.length === 0 && !uploading && (
              <p style={{ fontSize: "0.78rem", color: "#333", textAlign: "center", marginTop: "2rem" }}>No documents yet</p>
            )}
          </div>
        </div>

        {/* Chat area */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>

          {!selectedDoc ? (
            <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column", gap: "1rem" }}>
              <div style={{ fontSize: "3rem" }}>🧠</div>
              <h2 style={{ fontFamily: "'DM Serif Display', serif", color: "#fff", margin: 0 }}>Self-Healing RAG</h2>
              <p style={{ color: "#444", fontSize: "0.9rem", textAlign: "center", maxWidth: 380 }}>
                Upload a document on the left, then ask questions. The critic agent will verify every answer for hallucinations.
              </p>
              <div style={{ display: "flex", gap: "1.5rem", marginTop: "1rem" }}>
                {[
                  { icon: "🔍", label: "Retrieve" },
                  { icon: "💬", label: "Generate" },
                  { icon: "🧐", label: "Critique" },
                  { icon: "🔄", label: "Reformulate" },
                ].map(item => (
                  <div key={item.label} style={{ textAlign: "center" }}>
                    <div style={{ fontSize: "1.5rem" }}>{item.icon}</div>
                    <p style={{ fontSize: "0.72rem", color: "#444", margin: "0.3rem 0 0" }}>{item.label}</p>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <>
              {/* Doc header */}
              <div style={{ padding: "0.75rem 1.5rem", borderBottom: "1px solid #1A1A2E", display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <span style={{ fontSize: "0.85rem", color: "#E8E8E8" }}>📄 {selectedDoc.filename}</span>
                <span style={{ fontSize: "0.72rem", color: "#10B981" }}>● ready</span>
                <span style={{ fontSize: "0.72rem", color: "#444", marginLeft: "auto" }}>{selectedDoc.chunks} chunks indexed</span>
              </div>

              {/* Messages */}
              <div style={{ flex: 1, overflow: "auto", padding: "1.5rem" }}>
                {messages.length === 0 && (
                  <div style={{ textAlign: "center", color: "#333", marginTop: "3rem" }}>
                    <p style={{ fontSize: "0.9rem" }}>Ask anything about <strong style={{ color: "#666" }}>{selectedDoc.filename}</strong></p>
                  </div>
                )}
                {messages.map((msg, i) => (
                  <div key={i} style={{ marginBottom: "1.5rem" }}>
                    {msg.role === "user" && (
                      <div style={{ display: "flex", justifyContent: "flex-end" }}>
                        <div style={{ background: "#6366F1", borderRadius: "12px 12px 2px 12px", padding: "0.75rem 1rem", maxWidth: "70%", fontSize: "0.9rem" }}>
                          {msg.content}
                        </div>
                      </div>
                    )}
                    {msg.role === "assistant" && (
                      <div>
                        <div style={{ background: "#16161F", border: "1px solid #1A1A2E", borderRadius: "2px 12px 12px 12px", padding: "1rem", maxWidth: "85%" }}>
                          <div style={{ fontSize: "0.9rem", lineHeight: 1.7, color: "#D8D8E8" }}>
                            <ReactMarkdown>{msg.content}</ReactMarkdown>
                          </div>

                          {/* Metadata */}
                          <div style={{ marginTop: "0.75rem", paddingTop: "0.75rem", borderTop: "1px solid #1A1A2E", display: "flex", gap: "1rem", flexWrap: "wrap", alignItems: "center" }}>
                            <span style={{ fontSize: "0.72rem", color: confidenceColor(msg.confidence) }}>
                              ● Confidence: {(msg.confidence * 100).toFixed(0)}%
                            </span>
                            <span style={{ fontSize: "0.72rem", color: msg.critique_passed ? "#10B981" : "#EF4444" }}>
                              {msg.critique_passed ? "✓ Critique passed" : "✗ Critique failed"}
                            </span>
                            {msg.retry_count > 0 && (
                              <span style={{ fontSize: "0.72rem", color: "#F59E0B" }}>
                                🔄 {msg.retry_count} retr{msg.retry_count === 1 ? "y" : "ies"}
                              </span>
                            )}
                            {msg.status === "fallback" && (
                              <span style={{ fontSize: "0.72rem", color: "#EF4444" }}>⚠️ Fallback</span>
                            )}
                          </div>

                          {/* Sources */}
                          {msg.sources?.length > 0 && (
                            <div style={{ marginTop: "0.5rem" }}>
                              <p style={{ fontSize: "0.65rem", color: "#444", margin: "0 0 0.4rem", letterSpacing: "0.08em", textTransform: "uppercase" }}>Sources</p>
                              {msg.sources.map((s, j) => (
                                <div key={j} style={{ background: "#0A0A0F", borderRadius: 4, padding: "0.4rem 0.6rem", marginBottom: "0.3rem" }}>
                                  <p style={{ fontSize: "0.72rem", color: "#555", margin: 0 }}>{s.filename} · {(s.relevance_score * 100).toFixed(0)}% relevant</p>
                                  <p style={{ fontSize: "0.75rem", color: "#666", margin: "0.2rem 0 0", lineHeight: 1.5 }}>{s.text}...</p>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                    {msg.role === "error" && (
                      <p style={{ color: "#EF4444", fontSize: "0.85rem" }}>{msg.content}</p>
                    )}
                  </div>
                ))}
                {loading && (
                  <div style={{ display: "flex", gap: "0.4rem", padding: "0.75rem" }}>
                    {[0,1,2].map(i => (
                      <div key={i} style={{ width: 6, height: 6, borderRadius: "50%", background: "#6366F1",
                        animation: `bounce 1s ${i * 0.2}s infinite` }} />
                    ))}
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              {/* Input */}
              <div style={{ padding: "1rem 1.5rem", borderTop: "1px solid #1A1A2E" }}>
                <div style={{ display: "flex", gap: "0.75rem" }}>
                  <input
                    value={input}
                    onChange={e => setInput(e.target.value)}
                    onKeyDown={e => e.key === "Enter" && sendMessage()}
                    placeholder={`Ask about ${selectedDoc.filename}...`}
                    style={{ flex: 1, background: "#16161F", border: "1px solid #2A2A3E", borderRadius: 8, padding: "0.75rem 1rem", color: "#E8E8E8", fontSize: "0.9rem", outline: "none" }}
                  />
                  <button onClick={sendMessage} disabled={loading || !input.trim()}
                    style={{ padding: "0.75rem 1.25rem", background: loading ? "#2A2A3E" : "#6366F1", color: "#fff", border: "none", borderRadius: 8, cursor: loading ? "not-allowed" : "pointer", fontSize: "0.9rem" }}>
                    →
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      <style>{`
        @keyframes bounce { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        ::-webkit-scrollbar { width: 4px; } ::-webkit-scrollbar-track { background: transparent; } ::-webkit-scrollbar-thumb { background: #2A2A3E; border-radius: 2px; }
      `}</style>
    </div>
  );
}