"use client";

import { ArrowUp, BookOpen } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { useMe } from "@/components/reader-shell";
import { SupportCard } from "@/components/support-card";
import { api, errorText, useApi } from "@/lib/api";
import type { BookSet, Conversation } from "@/lib/types";

export function Talk({ id }: { id: string }) {
  const router = useRouter();
  const { me, reloadMe } = useMe();
  const { data: talk, error: loadError, reload, setData } = useApi<Conversation>(`/conversations/${id}`);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const count = talk?.messages.length ?? 0;
  const paused = talk?.support_state === "active";
  useEffect(() => {
    if (paused && !sending) {
      document.getElementById("support-title")?.scrollIntoView({ block: "start", behavior: "smooth" });
    } else if (count > 1 || sending) {
      end.current?.scrollIntoView({ block: "end", behavior: "smooth" });
    }
  }, [count, sending, paused]);

  if (!talk) {
    return (
      <main className="grid grow place-items-center p-8">
        {loadError ? <ErrorNote onRetry={reload}>{loadError.message}</ErrorNote> : <Hum label="Opening" />}
      </main>
    );
  }

  async function send(text: string) {
    const content = text.trim();
    if (!content || sending) return;
    setSending(content);
    setDraft("");
    setError("");
    try {
      setData(await api<Conversation>(`/conversations/${id}/messages`, "POST", { content }));
    } catch (reason) {
      setError(errorText(reason));
      // The reply may have been saved even though the connection dropped.
      const now = await api<Conversation>(`/conversations/${id}`).catch(() => null);
      if (now && now.messages.length > count) {
        setData(now);
        setError("");
      } else {
        setDraft(content);
      }
    }
    setSending(null);
    void reloadMe();
    box.current?.focus({ preventScroll: true });
  }

  async function findBooks() {
    setSearching(true);
    setError("");
    try {
      const set = await api<BookSet>(`/conversations/${id}/recommendations`, "POST", {});
      router.push(`/books/${set.id}`);
    } catch (reason) {
      setError(errorText(reason));
      setSearching(false);
    }
  }

  async function carryOn() {
    setSearching(true);
    try {
      setData(await api<Conversation>(`/conversations/${id}/support/acknowledge`, "POST"));
    } catch (reason) {
      setError(errorText(reason));
    }
    setSearching(false);
  }

  const last = talk.messages.at(-1);
  const quick = !sending && !paused && last?.role === "assistant" ? last.quick_replies : [];
  const found = talk.latest_set && talk.latest_set.status !== "failed" ? talk.latest_set : null;
  const canSearch = talk.can_search && !sending;
  const outOfMessages = me.remaining.messages === 0;

  return (
    <main className="wrap flex max-w-[48rem] grow flex-col">
      <header className="border-b border-line py-8 sm:py-10">
        <h1 className="text-[clamp(2rem,5vw,2.75rem)]">{talk.title}</h1>
        {found && (
          <Link href={`/books/${found.id}`} className="link ui mt-3 inline-block text-pencil">
            {found.status === "running" ? "Your books are being chosen" : "See the books from this conversation"}
          </Link>
        )}
      </header>

      <div className="grow space-y-7 py-8" aria-live="polite">
        {talk.messages.map((message) =>
          message.role === "assistant" ? (
            <p key={message.id} className="settle max-w-[38rem] text-xl leading-relaxed whitespace-pre-wrap">
              {message.content}
            </p>
          ) : (
            <ReaderLine key={message.id}>{message.content}</ReaderLine>
          ),
        )}
        {sending && (
          <>
            <ReaderLine>{sending}</ReaderLine>
            <Hum label="Thinking about what you said" />
          </>
        )}
        {paused && !sending && <SupportCard onContinue={carryOn} busy={searching} />}
        <div ref={end} className="scroll-mb-72" />
      </div>

      <div className="sticky bottom-0 -mx-2 bg-paper px-2 pt-3 pb-5">
        {canSearch && (
          <div
            className={
              talk.ready
                ? "settle mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-[3px] bg-cloth p-4 text-on-cloth sm:px-6"
                : "mb-2 text-right"
            }
          >
            {talk.ready && <p className="text-lg">Ready to look for your five books?</p>}
            <button
              type="button"
              onClick={findBooks}
              disabled={searching}
              className={talk.ready ? "btn btn-paper" : "link ui py-1.5 text-soft"}
            >
              {talk.ready && <BookOpen className="size-4" aria-hidden />}
              {searching ? "Starting…" : talk.ready ? "Find my books" : "Find my books now"}
            </button>
          </div>
        )}
        {quick.length > 0 && !talk.is_full && (
          <div className="mb-3 flex flex-wrap gap-2">
            {quick.map((text) => (
              <button
                key={text}
                type="button"
                onClick={() => send(text)}
                className="pencil min-h-11 rounded-[3px] border border-line bg-leaf px-3.5 py-1.5 text-left text-base leading-snug hover:border-pencil"
              >
                {text}
              </button>
            ))}
          </div>
        )}
        {error && (
          <div className="mb-3">
            <ErrorNote>{error}</ErrorNote>
          </div>
        )}
        {talk.is_full ? (
          <p className="ui text-soft">
            This conversation is full. You can look for books now, or{" "}
            <Link href="/begin" className="link">start a new one</Link>.
          </p>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void send(draft);
            }}
            className="flex items-end gap-2 rounded-[3px] border border-line bg-leaf p-1.5 focus-within:border-pencil"
          >
            <label htmlFor="message" className="sr-only">
              Your reply
            </label>
            <textarea
              id="message"
              ref={box}
              rows={1}
              maxLength={4000}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void send(draft);
                }
              }}
              placeholder={outOfMessages ? "No messages left for today" : "Write your reply"}
              disabled={outOfMessages}
              className="pencil field-sizing-content max-h-52 min-h-11 grow resize-none bg-transparent px-3 py-2 text-lg leading-normal outline-none"
            />
            <button
              className="btn btn-main size-11 shrink-0 p-0"
              disabled={!draft.trim() || !!sending}
              aria-label="Send"
            >
              <ArrowUp className="size-5" aria-hidden />
            </button>
          </form>
        )}
      </div>
    </main>
  );
}

function ReaderLine({ children }: { children: string }) {
  return (
    <p className="pencil ml-auto w-fit max-w-[34rem] border-r-2 border-pencil pr-5 text-xl leading-relaxed whitespace-pre-wrap">
      {children}
    </p>
  );
}
