import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../services/api";

import { LoadingState, Alert, EmptyState } from "../components/ui/Feedback";

const WELCOME_MESSAGE = {
  id: "welcome",
  role: "assistant",
  content:
    "Hello! I'm SecureDocs AI. Ask me a question about the documents you are authorized to access.",
  sources: [],
};

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

function Chat() {
  const { user, token } = useAuth();

  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [error, setError] = useState("");

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const refreshSessions = useCallback(async () => {
    const response = await apiRequest("/chat/sessions", {}, token);
    setSessions(Array.isArray(response?.sessions) ? response.sessions : []);
  }, [token]);

  useEffect(() => {
    let cancelled = false;

    async function loadHistory() {
      setHistoryLoading(true);
      try {
        const response = await apiRequest("/chat/sessions", {}, token);
        if (!cancelled) {
          setSessions(Array.isArray(response?.sessions) ? response.sessions : []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err?.message || "Unable to load chat history.");
        }
      } finally {
        if (!cancelled) setHistoryLoading(false);
      }
    }

    if (token) loadHistory();
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleNewChat() {
    if (loading) return;

    setError("");
    setQuestion("");
    setMessages([WELCOME_MESSAGE]);

    try {
      const response = await apiRequest(
        "/chat/sessions",
        {
          method: "POST",
          body: JSON.stringify({ title: "New chat" }),
        },
        token,
      );

      const session = response?.session;
      if (session?.id != null) {
        setActiveSessionId(session.id);
        setSessions((previous) => [
          session,
          ...previous.filter((item) => item.id !== session.id),
        ]);
      } else {
        setActiveSessionId(null);
      }

      inputRef.current?.focus();
    } catch (err) {
      setActiveSessionId(null);
      setError(err?.message || "Unable to start a new chat.");
    }
  }

  async function handleSelectSession(sessionId) {
    if (loading || sessionId === activeSessionId) return;

    setError("");
    setHistoryLoading(true);

    try {
      const response = await apiRequest(
        `/chat/sessions/${sessionId}`,
        {},
        token,
      );

      setActiveSessionId(response?.session?.id ?? sessionId);
      const loadedMessages = Array.isArray(response?.messages)
        ? response.messages.map((message) => ({
            id: message.id,
            role: message.role,
            content: message.content,
            sources: Array.isArray(message.sources) ? message.sources : [],
          }))
        : [];

      setMessages(loadedMessages.length ? loadedMessages : [WELCOME_MESSAGE]);
      setQuestion("");
    } catch (err) {
      setError(err?.message || "Unable to open this conversation.");
    } finally {
      setHistoryLoading(false);
    }
  }

  async function handleSendMessage(event) {
    event?.preventDefault();

    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || loading || historyLoading) return;

    if (trimmedQuestion.length > 2000) {
      setError("Your question cannot exceed 2000 characters.");
      return;
    }

    const userMessage = {
      id: `local-user-${Date.now()}`,
      role: "user",
      content: trimmedQuestion,
      sources: [],
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const response = await apiRequest(
        "/chat/query",
        {
          method: "POST",
          body: JSON.stringify({
            question: trimmedQuestion,
            session_id: activeSessionId,
          }),
        },
        token,
      );

      const returnedSessionId = response?.session_id ?? activeSessionId;
      setActiveSessionId(returnedSessionId);

      const assistantMessage = {
        id: `local-assistant-${Date.now()}`,
        role: "assistant",
        content: response?.answer || "The assistant returned an empty response.",
        sources: Array.isArray(response?.sources) ? response.sources : [],
      };

      setMessages((previous) => [...previous, assistantMessage]);

      await refreshSessions();
    } catch (err) {
      setError(err?.message || "Unable to get a response. Please try again.");
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }

  async function handleDeleteSession(event, sessionId) {
    event.stopPropagation();
    if (loading) return;

    const confirmed = window.confirm("Delete this conversation and its messages?");
    if (!confirmed) return;

    try {
      await apiRequest(
        `/chat/sessions/${sessionId}`,
        { method: "DELETE" },
        token,
      );

      setSessions((previous) => previous.filter((item) => item.id !== sessionId));

      if (activeSessionId === sessionId) {
        setActiveSessionId(null);
        setMessages([WELCOME_MESSAGE]);
        setQuestion("");
      }
    } catch (err) {
      setError(err?.message || "Unable to delete this conversation.");
    }
  }

  function renderSource(source, index) {
    const isPdf = source.source_type === "pdf";
    const isExcel = source.source_type === "xlsx";

    let location = "Source reference";
    if (isPdf && source.page != null) {
      location = `Page ${source.page}`;
    } else if (isExcel && source.worksheet && source.row != null) {
      location = `${source.worksheet} · Row ${source.row}`;
    } else if (isExcel && source.worksheet) {
      location = source.worksheet;
    }

    return (
      <div
        key={`${source.document_id ?? "source"}-${index}`}
        className="rounded-xl border border-slate-200 bg-white px-3 py-2"
      >
        <div className="flex items-start gap-2">
          <div className="mt-0.5 text-blue-600">
            {isPdf ? "PDF" : isExcel ? "XLSX" : "DOC"}
          </div>
          <div className="min-w-0">
            <p className="break-words text-sm font-medium text-slate-800">
              {source.document ||
                source.document_name ||
                source.title ||
                source.file_name ||
                (source.document_id ? `Document ${source.document_id}` : "Document")}
            </p>
            <p className="mt-1 text-xs text-slate-500">{location}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Link
              to="/dashboard"
              className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-lg font-bold text-white"
              aria-label="Back to dashboard"
            >
              S
            </Link>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">
                SecureDocs AI
              </h1>
              <p className="text-xs text-slate-500">
                Enterprise document assistant
              </p>
            </div>
          </div>

          <div className="hidden text-right sm:block">
            <p className="text-sm font-medium">
              {user?.full_name || user?.email || "Signed in"}
            </p>
            <p className="text-xs text-slate-500">
              {user?.role?.name || user?.role_name || "User"}
            </p>
          </div>

          <Link
            to="/dashboard"
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100"
          >
            Dashboard
          </Link>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 px-3 py-4 sm:flex-row sm:px-6 sm:py-6">
        <aside className="flex w-full shrink-0 flex-col rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:w-72">
          <button
            type="button"
            onClick={handleNewChat}
            disabled={loading}
            className="mb-3 flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            <span aria-hidden="true">＋</span> New chat
          </button>

          <div className="mb-2 px-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            Recent conversations
          </div>

          <div className="max-h-52 space-y-1 overflow-y-auto sm:max-h-[calc(100vh-250px)]">
            {historyLoading && (
              <div className="px-2 py-3">
                <LoadingState label="Loading history..." />
              </div>
            )}

            {!historyLoading && sessions.length === 0 && (
              <div className="px-2 py-3">
                <p className="text-sm leading-5 text-slate-400">
                  No conversations yet. Click New chat to start.
                </p>
              </div>
            )}

            {sessions.map((session) => (
              <div
                key={session.id}
                className={`group flex items-start gap-1 rounded-xl transition ${
                  activeSessionId === session.id
                    ? "bg-blue-50 ring-1 ring-blue-100"
                    : "hover:bg-slate-50"
                }`}
              >
                <button
                  type="button"
                  onClick={() => handleSelectSession(session.id)}
                  className="min-w-0 flex-1 px-3 py-3 text-left"
                  title={session.title}
                >
                  <span className="block truncate text-sm font-medium text-slate-800">
                    {session.title || "New chat"}
                  </span>
                  <span className="mt-1 block text-xs text-slate-400">
                    {formatDate(session.created_at)}
                    {session.message_count
                      ? ` · ${session.message_count} messages`
                      : ""}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={(event) => handleDeleteSession(event, session.id)}
                  aria-label={`Delete ${session.title || "chat"}`}
                  title="Delete conversation"
                  className="mr-1 mt-2 rounded-lg px-2 py-1 text-xs text-slate-400 opacity-100 transition hover:bg-red-50 hover:text-red-600 sm:opacity-0 sm:group-hover:opacity-100"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </aside>

        <section className="flex min-w-0 flex-1 flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
          <div className="mb-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
              <span className="h-2 w-2 rounded-full bg-blue-500" />
              Secure document search
            </div>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">
              Ask your documents
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">
              Get answers from documents you are permitted to access, with
              source references.
            </p>
          </div>

          <section
            className="min-h-64 flex-1 space-y-5"
            aria-label="Chat messages"
            aria-live="polite"
          >
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`w-full max-w-3xl rounded-2xl px-4 py-4 sm:px-5 ${
                    message.role === "user"
                      ? "bg-blue-600 text-white"
                      : "border border-slate-200 bg-white shadow-sm"
                  }`}
                >
                  <div className="mb-2 text-xs font-semibold">
                    <span
                      className={
                        message.role === "user"
                          ? "text-blue-100"
                          : "text-slate-500"
                      }
                    >
                      {message.role === "user" ? "You" : "SecureDocs AI"}
                    </span>
                  </div>
                  <p
                    className={`whitespace-pre-wrap break-words text-sm leading-7 ${
                      message.role === "user" ? "text-white" : "text-slate-800"
                    }`}
                  >
                    {message.content}
                  </p>

                  {message.role === "assistant" &&
                    message.sources?.length > 0 && (
                      <div className="mt-5 border-t border-slate-100 pt-4">
                        <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Sources
                        </p>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {message.sources.map(renderSource)}
                        </div>
                      </div>
                    )}
                </div>
              </div>
            ))}

            {(loading || historyLoading) && (
              <div className="flex justify-start">
                <div className="rounded-2xl border border-slate-200 bg-white px-5 py-4">
                  <LoadingState
                    label={
                      historyLoading
                        ? "Loading conversation..."
                        : "Searching authorized documents..."
                    }
                  />
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </section>

          {error && (
            <div className="mt-4">
              <Alert type="error">{error}</Alert>
            </div>
          )}

          <form
            onSubmit={handleSendMessage}
            className="mt-6 rounded-2xl border border-slate-200 bg-white p-3 sm:p-4"
          >
            <label
              htmlFor="chat-question"
              className="mb-2 block text-xs font-medium text-slate-500"
            >
              Message SecureDocs AI
            </label>
            <textarea
              id="chat-question"
              ref={inputRef}
              value={question}
              onChange={(event) => {
                setQuestion(event.target.value);
                if (error) setError("");
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  handleSendMessage(event);
                }
              }}
              placeholder="Ask a question about your authorized documents…"
              rows={3}
              maxLength={2000}
              disabled={loading || historyLoading}
              className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm leading-6 outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:bg-white focus:ring-4 focus:ring-blue-50 disabled:cursor-not-allowed disabled:opacity-60"
            />
            <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-400">
                Enter to send · Shift + Enter for a new line
                <span className="ml-2">{question.length}/2000</span>
              </p>
              <button
                type="submit"
                disabled={loading || historyLoading || !question.trim()}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <span className="sd-spinner" aria-hidden="true" />
                    Thinking...
                  </>
                ) : (
                  <>
                    Send message <span aria-hidden="true">↑</span>
                  </>
                )}
              </button>
            </div>
          </form>

          <p className="mt-3 text-center text-xs text-slate-400">
            Answers use authorized document context. Verify important
            information against the cited source.
          </p>
        </section>
      </main>
    </div>
  );
}

export default Chat;
