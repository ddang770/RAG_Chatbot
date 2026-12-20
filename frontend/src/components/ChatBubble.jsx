import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  FileText,
  MessageCircle,
  RefreshCw,
  Scissors,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import {
  checkHealth,
  createChatSession,
  getApiBaseUrl,
  getSessionMessages,
  listDocuments,
  sendSessionMessage,
} from '../api/ragApi';
import { QUICK_CHAT_PROMPTS } from '../data/barberData';

const SESSION_STORAGE_KEY = 'crown_barber_rag_session_id';

const WELCOME_MESSAGE = {
  id: 'welcome',
  role: 'assistant',
  content:
    'Xin chào quý khách! Tôi là Chuyên Gia Tư Vấn Tóc của The Crown Barber House. Hãy cho tôi biết dáng mặt, chất tóc (dày, mỏng, dầu, xoăn...) hoặc dịch vụ bạn quan tâm để tôi tư vấn chi tiết dựa trên tài liệu chuyên môn của tiệm.',
  sources: [],
};

function SourceAccordion({ sources }) {
  const [expanded, setExpanded] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="chat-sources">
      <button
        type="button"
        className="chat-sources-toggle"
        onClick={() => setExpanded((prev) => !prev)}
      >
        <FileText size={13} />
        <span>Nguồn tham khảo ({sources.length})</span>
        {expanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>

      {expanded && (
        <div className="chat-sources-list">
          {sources.map((src, idx) => (
            <div key={src.id ?? idx} className="chat-source-item">
              <div className="chat-source-meta">
                <span>Đoạn #{idx + 1}</span>
                {typeof src.similarity === 'number' && (
                  <span className="chat-source-score">
                    Độ khớp {Math.round(src.similarity * 100)}%
                  </span>
                )}
              </div>
              <p className="chat-source-content">{src.content}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ChatBubble({
  isOpen,
  onToggle,
  externalPrompt,
  onExternalPromptConsumed,
}) {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState(() => {
    const saved = localStorage.getItem(SESSION_STORAGE_KEY);
    return saved ? Number(saved) : null;
  });
  const [backendStatus, setBackendStatus] = useState('checking'); // checking | online | offline
  const [docCount, setDocCount] = useState(0);
  const [errorBanner, setErrorBanner] = useState('');

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const sendingRef = useRef(false);

  // Scroll to bottom when messages or loading state changes
  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isLoading, isOpen]);

  // Focus input when opened
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 180);
    }
  }, [isOpen]);

  // Check backend health & load documents when chat opens
  useEffect(() => {
    if (!isOpen) return;

    let cancelled = false;
    async function initConnection() {
      try {
        await checkHealth();
        if (cancelled) return;
        setBackendStatus('online');
        setErrorBanner('');

        try {
          const docsRes = await listDocuments();
          if (!cancelled) {
            setDocCount(Array.isArray(docsRes.documents) ? docsRes.documents.length : 0);
          }
        } catch {
          // Non-fatal
        }

        // Restore previous session messages if available
        if (sessionId) {
          try {
            const history = await getSessionMessages(sessionId);
            if (!cancelled && history.length > 0) {
              setMessages([
                WELCOME_MESSAGE,
                ...history.map((m, idx) => ({
                  id: m.id ?? `hist-${idx}`,
                  role: m.role,
                  content: m.content,
                  sources: m.sources || [],
                })),
              ]);
            }
          } catch {
            // Session may no longer exist; reset cleanly
            localStorage.removeItem(SESSION_STORAGE_KEY);
            if (!cancelled) setSessionId(null);
          }
        }
      } catch {
        if (!cancelled) {
          setBackendStatus('offline');
        }
      }
    }

    initConnection();
    return () => {
      cancelled = true;
    };
  }, [isOpen]);

  // Handle prompt triggered from landing page cards
  useEffect(() => {
    if (isOpen && externalPrompt) {
      handleSend(externalPrompt);
      onExternalPromptConsumed?.();
    }
  }, [isOpen, externalPrompt]);

  async function ensureSession() {
    if (sessionId) return sessionId;
    const session = await createChatSession('Tư vấn tóc — The Crown Barber');
    setSessionId(session.id);
    localStorage.setItem(SESSION_STORAGE_KEY, String(session.id));
    return session.id;
  }

  async function handleSend(customText) {
    const text = (typeof customText === 'string' ? customText : input).trim();
    if (!text || sendingRef.current) return;

    sendingRef.current = true;
    setErrorBanner('');
    setInput('');

    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: text,
      sources: [],
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    try {
      let activeSessionId = await ensureSession();
      let reply;

      try {
        reply = await sendSessionMessage(activeSessionId, { query: text, topK: 5 });
      } catch (err) {
        // If stored session was deleted on server, recreate session once and retry
        if (err.status === 404) {
          localStorage.removeItem(SESSION_STORAGE_KEY);
          setSessionId(null);
          const freshSession = await createChatSession('Tư vấn tóc — The Crown Barber');
          activeSessionId = freshSession.id;
          setSessionId(activeSessionId);
          localStorage.setItem(SESSION_STORAGE_KEY, String(activeSessionId));
          reply = await sendSessionMessage(activeSessionId, { query: text, topK: 5 });
        } else {
          throw err;
        }
      }

      setBackendStatus('online');
      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          content: reply.content,
          sources: reply.sources || [],
          usage: reply.usage || null,
        },
      ]);
    } catch (err) {
      const isNetworkError = err instanceof TypeError;
      if (isNetworkError) {
        setBackendStatus('offline');
      }
      const fallbackMessage = isNetworkError
        ? `Không thể kết nối tới RAG Backend (${getApiBaseUrl()}). Vui lòng kiểm tra server FastAPI đang chạy.`
        : `Đã xảy ra lỗi khi tư vấn: ${err.message}`;

      setErrorBanner(fallbackMessage);
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          role: 'assistant',
          content: fallbackMessage,
          sources: [],
          isError: true,
        },
      ]);
    } finally {
      setIsLoading(false);
      sendingRef.current = false;
    }
  }

  function handleResetSession() {
    localStorage.removeItem(SESSION_STORAGE_KEY);
    setSessionId(null);
    setMessages([WELCOME_MESSAGE]);
    setErrorBanner('');
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="chat-widget-root">
      {/* Chat Drawer */}
      {isOpen && (
        <section
          className="chat-panel"
          role="dialog"
          aria-label="Chuyên gia tư vấn tóc AI"
        >
          {/* Header */}
          <header className="chat-header">
            <div className="chat-header-identity">
              <div className="chat-avatar">
                <Scissors size={18} />
              </div>
              <div>
                <h3 className="chat-title">Chuyên Gia Tư Vấn Tóc</h3>
                <div className="chat-status-row">
                  <span
                    className={`status-dot ${
                      backendStatus === 'online'
                        ? 'online'
                        : backendStatus === 'offline'
                        ? 'offline'
                        : 'checking'
                    }`}
                  />
                  <span className="chat-status-text">
                    {backendStatus === 'online'
                      ? `Trực tuyến · ${docCount} tài liệu`
                      : backendStatus === 'offline'
                      ? 'Chưa kết nối RAG API'
                      : 'Đang kết nối...'}
                  </span>
                </div>
              </div>
            </div>

            <div className="chat-header-actions">
              <button
                type="button"
                className="chat-icon-btn"
                onClick={handleResetSession}
                title="Cuộc trò chuyện mới"
                aria-label="Cuộc trò chuyện mới"
              >
                <RefreshCw size={15} />
              </button>
              <button
                type="button"
                className="chat-icon-btn"
                onClick={onToggle}
                title="Đóng hộp chat"
                aria-label="Đóng hộp chat"
              >
                <X size={17} />
              </button>
            </div>
          </header>

          {errorBanner && backendStatus === 'offline' && (
            <div className="chat-offline-banner">
              Chưa kết nối được tới <code>{getApiBaseUrl()}</code>. Hãy chạy{' '}
              <code>uvicorn app.main:app --reload</code>.
            </div>
          )}

          {/* Messages */}
          <div className="chat-messages">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`chat-bubble-row ${msg.role === 'user' ? 'user' : 'assistant'}`}
              >
                <div
                  className={`chat-bubble ${msg.role === 'user' ? 'user' : 'assistant'} ${
                    msg.isError ? 'error' : ''
                  }`}
                >
                  <p className="chat-bubble-text">{msg.content}</p>
                  {msg.role === 'assistant' && msg.usage && typeof msg.usage.total_tokens === 'number' && (
                    <div className="chat-usage-pill">
                      <span>{msg.usage.total_tokens.toLocaleString('vi-VN')} tokens</span>
                      {msg.usage.tokens_saved > 0 && (
                        <span className="chat-usage-saved">
                          · tiết kiệm {msg.usage.tokens_saved.toLocaleString('vi-VN')}
                        </span>
                      )}
                      {msg.usage.embedding_cached && (
                        <span className="chat-usage-saved">· cache</span>
                      )}
                    </div>
                  )}
                  {msg.role === 'assistant' && <SourceAccordion sources={msg.sources} />}
                </div>
              </div>
            ))}

            {isLoading && (
              <div className="chat-bubble-row assistant">
                <div className="chat-bubble assistant typing">
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                </div>
              </div>
            )}

            {/* Quick suggestion chips on fresh conversation */}
            {messages.length <= 1 && !isLoading && (
              <div className="chat-suggestions">
                <span className="chat-suggestions-label">
                  <Sparkles size={12} /> Gợi ý câu hỏi nhanh
                </span>
                <div className="chat-suggestions-grid">
                  {QUICK_CHAT_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="chat-suggestion-chip"
                      onClick={() => handleSend(prompt)}
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <form
            className="chat-input-bar"
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
          >
            <textarea
              ref={inputRef}
              rows={1}
              className="chat-input"
              placeholder="Hỏi về kiểu tóc, dáng mặt, bảng giá..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
            />
            <button
              type="submit"
              className="chat-send-btn"
              disabled={!input.trim() || isLoading}
              aria-label="Gửi tin nhắn"
            >
              <Send size={16} />
            </button>
          </form>
        </section>
      )}

      {/* Floating Launcher Button */}
      <div className="chat-launcher-wrap">
        {!isOpen && (
          <button
            type="button"
            className="chat-launcher-tooltip"
            onClick={onToggle}
          >
            <Sparkles size={13} />
            <span>Tư vấn kiểu tóc cùng chuyên gia AI</span>
          </button>
        )}

        <button
          type="button"
          className={`chat-launcher-btn ${isOpen ? 'open' : ''}`}
          onClick={onToggle}
          aria-label={isOpen ? 'Đóng tư vấn tóc' : 'Mở chuyên gia tư vấn tóc'}
        >
          {isOpen ? <X size={22} /> : <MessageCircle size={22} />}
          {!isOpen && <span className="chat-launcher-pulse" />}
        </button>
      </div>
    </div>
  );
}
