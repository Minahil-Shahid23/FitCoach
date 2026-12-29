"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { Send, TriangleAlert, Zap } from "@/components/icons";
import { LAST_SESSION, QUICK_PROMPTS, mockCoachReply } from "@/lib/data";

type Msg = { id: number; from: "bot" | "user"; text: string };

const INITIAL: Msg[] = [
  {
    id: 1,
    from: "bot",
    text: "Your right knee bent inward during rep 6. Want to know why?",
  },
  { id: 2, from: "user", text: "What is knee valgus?" },
  { id: 3, from: "bot", text: mockCoachReply("knee valgus") },
];

export default function ChatbotPage() {
  const [messages, setMessages] = useState<Msg[]>(INITIAL);
  const [input, setInput] = useState("");
  const [typing, setTyping] = useState(false);
  const nextId = useRef(4);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    listRef.current?.scrollTo({
      top: listRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, typing]);

  function send(text: string) {
    const q = text.trim();
    if (!q || typing) return;
    setMessages((m) => [...m, { id: nextId.current++, from: "user", text: q }]);
    setInput("");
    setTyping(true);
    // TODO (FYP-II): replace with the real chatbot API call
    setTimeout(() => {
      setMessages((m) => [
        ...m,
        { id: nextId.current++, from: "bot", text: mockCoachReply(q) },
      ]);
      setTyping(false);
    }, 700);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    send(input);
  }

  return (
    <main className="w-full px-5 py-6 lg:px-10">
      <h1 className="text-3xl font-semibold">Ask your coach</h1>
      <p className="mt-1 text-sm text-muted">
        Get plain-English answers about the feedback you received.
      </p>

      <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,2.2fr)_minmax(0,1fr)]">
        <section className="soft-shadow flex h-[calc(100vh-14rem)] min-h-[420px] flex-col overflow-hidden rounded-2xl bg-card">
          <header className="flex items-center gap-3 border-b border-line px-5 py-3">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-mint text-brand">
              <Zap size={16} />
            </span>
            <div>
              <p className="text-sm font-semibold">Form coach</p>
              <p className="text-[11px] text-muted">Knows your latest session</p>
            </div>
          </header>

          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`fade-up flex ${m.from === "user" ? "justify-end" : "justify-start"}`}
              >
                <p
                  className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-[13px] leading-relaxed ${
                    m.from === "user"
                      ? "bg-brand text-white"
                      : "bg-inset text-ink"
                  }`}
                >
                  {m.text}
                </p>
              </div>
            ))}
            {typing && (
              <p className="w-fit rounded-2xl bg-inset px-4 py-2.5 text-[13px] text-muted">
                Typing…
              </p>
            )}
          </div>

          <div className="space-y-3 px-5 pb-4">
            <div className="flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => send(p)}
                  className="rounded-full border border-line bg-card px-3 py-1.5 text-[11px] hover:bg-inset"
                >
                  {p}
                </button>
              ))}
            </div>
            <form onSubmit={onSubmit} className="flex items-center gap-2">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Type a message"
                aria-label="Message"
                className="w-full rounded-full bg-inset px-4 py-3 text-sm outline-none placeholder:text-muted focus:ring-2 focus:ring-brand/40"
              />
              <button
                type="submit"
                aria-label="Send"
                disabled={!input.trim() || typing}
                className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-brand text-white disabled:opacity-50"
              >
                <Send size={16} />
              </button>
            </form>
          </div>
        </section>

        <aside className="soft-shadow h-fit rounded-2xl bg-card p-5">
          <h2 className="text-sm font-semibold">Latest session</h2>
          <dl className="mt-3 space-y-2 text-xs">
            <Row k="Exercise" v={LAST_SESSION.exercise} />
            <Row k="Reps" v={String(LAST_SESSION.reps)} />
            <Row k="Avg form score" v={String(LAST_SESSION.avgScore)} />
            <Row k="Flagged reps" v={LAST_SESSION.flaggedReps} />
          </dl>
          <p className="mt-4 flex items-start gap-2 rounded-xl bg-peach px-3 py-2.5 text-xs text-[#9a4b14]">
            <TriangleAlert size={14} className="mt-0.5 shrink-0" />
            {LAST_SESSION.issue}
          </p>
        </aside>
      </div>
    </main>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{k}</dt>
      <dd className="font-semibold">{v}</dd>
    </div>
  );
}
