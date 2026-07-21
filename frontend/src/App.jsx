import { useEffect, useRef, useState } from "react";
import { sendChat } from "./api.js";

function getSessionId() {
  const key = "fs_session_id";
  let id = localStorage.getItem(key);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(key, id);
  }
  return id;
}

export default function App() {
  const [sessionId] = useState(() => getSessionId());
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi — I'm your field-service assistant. Ask about procedures from the knowledge base, or about your work orders.",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function onSubmit(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || busy) return;

    setInput("");
    setError("");
    setMessages((prev) => [...prev, { role: "user", text }]);
    setBusy(true);
    try {
      const { reply } = await sendChat(sessionId, text);
      setMessages((prev) => [...prev, { role: "assistant", text: reply }]);
    } catch (err) {
      setError(err.message || "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <header className="header">
        <h1>Field-Service Assistant</h1>
        <p className="sub">Technician chat · knowledge + work orders</p>
      </header>

      <main className="messages">
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            <div className="role">{m.role === "user" ? "You" : "Assistant"}</div>
            <div className="text">{m.text}</div>
          </div>
        ))}
        {busy && (
          <div className="bubble assistant">
            <div className="role">Assistant</div>
            <div className="text muted">Thinking…</div>
          </div>
        )}
        <div ref={bottomRef} />
      </main>

      {error && <div className="error">{error}</div>}

      <form className="composer" onSubmit={onSubmit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about a procedure or a work order…"
          disabled={busy}
          autoFocus
        />
        <button type="submit" disabled={busy || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
