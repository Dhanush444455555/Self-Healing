import React, { useState, useRef, useEffect } from 'react';
import { Bot, ShieldCheck, X, Send, Loader2 } from 'lucide-react';
import { api } from '../services/api';

const QUICK_PROMPTS = [
  'What is AEGIS? Explain from scratch',
  'How do the agents work?',
  'How do I upload & repair a ZIP?',
  'Why did this error happen?'
];

export default function ExplainableAIChatbot({ swarm, activeView, activeTab }) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! I am **Aegis Agent** 🤖\n\nNew to this project? Ask me anything—what AEGIS does, how each agent works, how to upload a ZIP, or why an error occurred!'
    }
  ]);

  const endRef = useRef(null);

  useEffect(() => {
    if (open && endRef.current) {
      endRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, open]);

  const sendQuestion = async (text) => {
    const q = (text ?? input).trim();
    if (!q || loading) return;

    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    if (!text) setInput('');
    setLoading(true);

    const s = swarm?.s || {};
    const context = {
      view: activeView,
      tab: activeTab,
      failure: s.failure || null,
      diff: s.diff || null,
      decision: s.decision || null,
      needsApproval: Boolean(s.needs)
    };

    try {
      const res = await api.askExplainableAI(q, swarm?.activeProjectId || null, context);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res?.answer || 'No explanation returned.' }
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: `Could not reach backend Explainable AI (${err?.message || 'offline'}). Ensure the backend is running on port 8000.`
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ position: 'fixed', bottom: 20, right: 20, zIndex: 9999 }}>
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open Aegis Agent"
          title="Ask Aegis Agent"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            padding: '10px 15px',
            borderRadius: 999,
            background: 'linear-gradient(135deg, #06b6d4, #2563eb)',
            color: '#fff',
            border: '1px solid rgba(56, 189, 248, 0.65)',
            boxShadow: '0 8px 28px rgba(6, 182, 212, 0.4)',
            fontWeight: 700,
            fontSize: 13,
            cursor: 'pointer'
          }}
        >
          <Bot size={20} />
          <span>Aegis Agent</span>
        </button>
      ) : (
        <div
          style={{
            width: 365,
            maxWidth: 'calc(100vw - 32px)',
            height: 490,
            maxHeight: 'calc(100vh - 48px)',
            display: 'flex',
            flexDirection: 'column',
            borderRadius: 14,
            background: 'rgba(10, 15, 28, 0.96)',
            border: '1px solid rgba(56, 189, 248, 0.35)',
            boxShadow: '0 16px 48px rgba(0, 0, 0, 0.65)',
            backdropFilter: 'blur(16px)',
            overflow: 'hidden',
            color: '#e2e8f0'
          }}
        >
          {/* Header */}
          <div
            style={{
              padding: '12px 14px',
              borderBottom: '1px solid rgba(148, 163, 184, 0.16)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              background: 'rgba(15, 23, 42, 0.9)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <div
                style={{
                  width: 30,
                  height: 30,
                  borderRadius: 8,
                  display: 'grid',
                  placeItems: 'center',
                  background: 'linear-gradient(135deg, #06b6d4, #2563eb)'
                }}
              >
                <Bot size={17} color="#fff" />
              </div>
              <div>
                <div style={{ fontSize: 13, fontWeight: 700, color: '#f8fafc', display: 'flex', alignItems: 'center', gap: 5 }}>
                  Aegis Agent <ShieldCheck size={13} style={{ color: '#38bdf8' }} />
                </div>
                <div style={{ fontSize: 10, color: '#94a3b8' }}>
                  Your guide to the AEGIS platform &amp; repairs
                </div>
              </div>
            </div>
            <button
              onClick={() => setOpen(false)}
              aria-label="Close Explainable AI Chatbot"
              style={{
                background: 'transparent',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                padding: 4
              }}
            >
              <X size={16} />
            </button>
          </div>

          {/* Quick prompts */}
          <div
            style={{
              padding: '8px 12px',
              display: 'flex',
              gap: 6,
              flexWrap: 'wrap',
              borderBottom: '1px solid rgba(148, 163, 184, 0.1)'
            }}
          >
            {QUICK_PROMPTS.map((qp) => (
              <button
                key={qp}
                onClick={() => sendQuestion(qp)}
                disabled={loading}
                style={{
                  fontSize: 11,
                  padding: '4px 8px',
                  borderRadius: 999,
                  background: 'rgba(56, 189, 248, 0.1)',
                  border: '1px solid rgba(56, 189, 248, 0.25)',
                  color: '#7dd3fc',
                  cursor: 'pointer'
                }}
              >
                {qp}
              </button>
            ))}
          </div>

          {/* Messages */}
          <div
            style={{
              flex: 1,
              overflowY: 'auto',
              padding: 12,
              display: 'flex',
              flexDirection: 'column',
              gap: 10
            }}
          >
            {messages.map((m, idx) => (
              <div
                key={idx}
                style={{
                  alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '86%',
                  padding: '9px 12px',
                  borderRadius: 10,
                  fontSize: 12.5,
                  lineHeight: 1.5,
                  whiteSpace: 'pre-wrap',
                  background:
                    m.role === 'user'
                      ? 'linear-gradient(135deg, #0284c7, #2563eb)'
                      : 'rgba(30, 41, 59, 0.85)',
                  color: m.role === 'user' ? '#ffffff' : '#e2e8f0',
                  border:
                    m.role === 'user'
                      ? 'none'
                      : '1px solid rgba(148, 163, 184, 0.18)'
                }}
              >
                {m.text}
              </div>
            ))}
            {loading && (
              <div
                style={{
                  alignSelf: 'flex-start',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  fontSize: 12,
                  color: '#94a3b8'
                }}
              >
                <Loader2 size={13} className="spin" /> Thinking...
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion();
            }}
            style={{
              padding: 10,
              borderTop: '1px solid rgba(148, 163, 184, 0.16)',
              display: 'flex',
              gap: 8,
              background: 'rgba(15, 23, 42, 0.9)'
            }}
          >
            <input
              className="inp"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask why an error happened or how a fix works..."
              style={{ flex: 1, fontSize: 12, padding: '8px 10px' }}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="btn sm"
              style={{
                background: 'rgba(56, 189, 248, 0.2)',
                borderColor: '#38bdf8',
                color: '#38bdf8',
                padding: '0 12px'
              }}
            >
              <Send size={14} />
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
