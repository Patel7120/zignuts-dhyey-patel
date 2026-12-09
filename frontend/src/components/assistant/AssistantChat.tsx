"use client";

import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import clsx from "clsx";
import { ArrowUp, CircleAlert, RotateCw, Sparkles } from "lucide-react";
import { ApiError, api, errorMessage } from "@/lib/api";
import { Avatar } from "@/components/ui/Avatar";
import { useSession } from "@/components/shell/SessionContext";
import { AnswerText } from "@/components/assistant/AnswerText";

interface Message {
  id: number;
  role: "user" | "assistant" | "error";
  text: string;
  /** For error bubbles: the question to retry. */
  retry?: string;
}

const SUGGESTIONS = [
  "Hours on Project A this month?",
  "Who manages Project B?",
  "Which projects are near their cap?",
];

const MAX_CHARS = 500; // POST /assistant/ask accepts 1-500 characters

function friendlyError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 503) return "The assistant isn't configured on this server. Ask an administrator to add an AI provider key.";
    if (err.status === 404) return "The assistant isn't available on this server yet.";
    if (err.status === 502) return "The AI provider couldn't answer just now. Please try again in a moment.";
    if (err.status === 403) return "Your account doesn't have access to the assistant.";
  }
  return errorMessage(err);
}

function TypingIndicator() {
  return (
    <div className="flex items-start gap-3" role="status" aria-label="Assistant is thinking">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
        <Sparkles className="h-3.5 w-3.5" aria-hidden />
      </span>
      <div className="flex items-center gap-2 rounded-2xl rounded-tl-md border border-zinc-200/80 bg-white px-4 py-3 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
        <span className="text-sm text-zinc-500">Thinking</span>
        <span className="flex gap-1" aria-hidden>
          {[0, 1, 2].map((i) => (
            <span
              key={i}
              className="h-1.5 w-1.5 rounded-full bg-zinc-400 motion-safe:animate-[typing_1.2s_ease-in-out_infinite]"
              style={{ animationDelay: `${i * 0.15}s` }}
            />
          ))}
        </span>
      </div>
    </div>
  );
}

export function AssistantChat({ compact }: { compact?: boolean }) {
  const { me } = useSession();
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const nextId = useRef(1);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);

  // Auto-grow the textarea up to ~6 lines.
  useLayoutEffect(() => {
    const el = textarea.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [draft]);

  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, pending]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || pending) return;
    setMessages((m) => [...m, { id: nextId.current++, role: "user", text: q }]);
    setDraft("");
    setPending(true);
    try {
      const res = await api.ask(q);
      setMessages((m) => [...m, { id: nextId.current++, role: "assistant", text: res.answer }]);
    } catch (err) {
      setMessages((m) => [...m, { id: nextId.current++, role: "error", text: friendlyError(err), retry: q }]);
    } finally {
      setPending(false);
      textarea.current?.focus();
    }
  }

  function retry(msg: Message) {
    if (!msg.retry || pending) return;
    // Drop the failed exchange, then ask again.
    setMessages((m) => {
      const idx = m.findIndex((x) => x.id === msg.id);
      return idx > 0 ? m.slice(0, idx - 1) : m.filter((x) => x.id !== msg.id);
    });
    void ask(msg.retry);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void ask(draft);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void ask(draft);
    }
  }

  const empty = messages.length === 0 && !pending;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div ref={scroller} className={clsx("min-h-0 flex-1 overflow-y-auto", compact ? "px-6 py-5" : "px-5 py-6 sm:px-8")}>
        {empty ? (
          <div className="flex h-full flex-col items-center justify-center py-8 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-600/20">
              <Sparkles className="h-5 w-5" aria-hidden />
            </span>
            <h3 className="mt-4 text-base font-semibold text-zinc-900">How can I help, {me.name.split(" ")[0]}?</h3>
            <p className="mt-1 max-w-sm text-sm text-zinc-500">
              Ask about hours, budgets and teams on the projects you can see.
            </p>
            <div className="mt-6 flex max-w-md flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => void ask(s)}
                  className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-sm text-zinc-700 shadow-[0_1px_2px_rgba(16,24,40,0.04)] hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none motion-safe:transition-all motion-safe:duration-150"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <ol className="space-y-5" aria-live="polite">
            {messages.map((m) => (
              <li key={m.id}>
                {m.role === "user" ? (
                  <div className="flex items-start justify-end gap-3">
                    <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-indigo-600 px-4 py-2.5 text-sm whitespace-pre-wrap text-white shadow-sm shadow-indigo-600/20">
                      {m.text}
                    </div>
                    <Avatar name={me.name} size="sm" />
                  </div>
                ) : (
                  <div className="flex items-start gap-3">
                    <span
                      className={clsx(
                        "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-white",
                        m.role === "error" ? "bg-rose-500" : "bg-gradient-to-br from-indigo-500 to-violet-600",
                      )}
                    >
                      {m.role === "error" ? (
                        <CircleAlert className="h-3.5 w-3.5" aria-hidden />
                      ) : (
                        <Sparkles className="h-3.5 w-3.5" aria-hidden />
                      )}
                    </span>
                    <div
                      className={clsx(
                        "max-w-[85%] rounded-2xl rounded-tl-md border px-4 py-2.5 text-sm leading-relaxed shadow-[0_1px_2px_rgba(16,24,40,0.04)]",
                        m.role === "error"
                          ? "border-rose-200 bg-rose-50/70 whitespace-pre-wrap text-rose-900"
                          : "border-zinc-200/80 bg-white text-zinc-800",
                      )}
                    >
                      {m.role === "error" && <span className="sr-only">Error: </span>}
                      {m.role === "assistant" ? <AnswerText text={m.text} /> : m.text}
                      {m.role === "error" && m.retry && (
                        <button
                          type="button"
                          onClick={() => retry(m)}
                          disabled={pending}
                          className="mt-2 flex items-center gap-1.5 text-xs font-medium text-rose-700 hover:text-rose-900 focus-visible:underline focus-visible:outline-none disabled:opacity-50"
                        >
                          <RotateCw className="h-3 w-3" aria-hidden />
                          Try again
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </li>
            ))}
            {pending && (
              <li>
                <TypingIndicator />
              </li>
            )}
          </ol>
        )}
      </div>

      <form onSubmit={onSubmit} className={clsx("border-t border-zinc-100 bg-white", compact ? "px-6 py-4" : "px-5 py-4 sm:px-8")}>
        <label htmlFor="assistant-input" className="sr-only">
          Ask a question
        </label>
        <div className="flex items-end gap-2 rounded-xl border border-zinc-200 bg-white p-1.5 pl-3.5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-500/20 motion-safe:transition-all motion-safe:duration-150">
          <textarea
            id="assistant-input"
            ref={textarea}
            data-autofocus
            rows={1}
            value={draft}
            maxLength={MAX_CHARS}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask about your projects…"
            className="max-h-40 min-h-[36px] flex-1 resize-none bg-transparent py-2 text-sm text-zinc-900 placeholder:text-zinc-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!draft.trim() || pending}
            aria-label="Send question"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white hover:bg-indigo-500 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none disabled:bg-zinc-200 disabled:text-zinc-400 motion-safe:transition-all motion-safe:duration-150"
          >
            <ArrowUp className="h-4 w-4" aria-hidden />
          </button>
        </div>
        <p className="mt-2 text-[11px] text-zinc-400">
          Enter to send · Shift + Enter for a new line · Answers use only data you can access.
        </p>
      </form>
    </div>
  );
}
