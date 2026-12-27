"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { Cover } from "@/components/cover";
import { useMe } from "@/components/reader-shell";
import { api, errorText, useApi } from "@/lib/api";
import type { BookSet, SetBook } from "@/lib/types";
import { BookEntry } from "./book-entry";
import { ShareButton } from "./share";
import { SwapDialog } from "./swap-dialog";

const STAGES = [
  { id: "searching", text: "Reading reviews and discussions for characters like you" },
  { id: "matching", text: "Comparing their stories with yours" },
  { id: "checking", text: "Checking each book in library catalogues" },
];

export function Books({ id }: { id: string }) {
  const { reloadMe } = useMe();
  const { data: set, error, reload, setData } = useApi<BookSet>(`/recommendations/${id}`, {
    polling: (s) => s.status === "running" || s.swap?.status === "running",
  });
  const [swapping, setSwapping] = useState<SetBook | null>(null);

  if (!set) {
    return (
      <main className="grid grow place-items-center p-8">
        {error ? <ErrorNote onRetry={reload}>{error.message}</ErrorNote> : <Hum label="Opening" />}
      </main>
    );
  }
  if (set.status === "running") return <Searching stage={set.stage} />;
  if (set.status === "failed") return <Failed set={set} />;

  const swapId = set.swap?.status === "running" ? set.swap.book_id : null;

  return (
    <main className="grow">
      <section className="bg-cloth text-on-cloth">
        <div className="wrap grid items-center gap-x-14 gap-y-10 py-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:py-16">
          <div>
            <h1 className="text-[clamp(2.25rem,5vw,3.5rem)]">
              {set.books.length === 5 ? "Your five books" : "Your books"}
            </h1>
            {set.portrait && (
              <p className="mt-5 text-xl leading-relaxed text-on-cloth-soft italic">{set.portrait}</p>
            )}
            <div className="mt-7 flex flex-wrap gap-3">
              <ShareButton set={set} onChange={setData} />
              <Link href={`/c/${set.conversation_id}`} className="btn border-on-cloth/40 hover:border-on-cloth">
                Back to the conversation
              </Link>
            </div>
          </div>
          <nav aria-label="Books in this list" className="grid grid-cols-5 items-end gap-2 sm:gap-4">
            {set.books.map((book) => (
              <a key={book.id} href={`#${book.id}`} aria-label={`${book.title} by ${book.author}`}>
                <Cover book={book} className="w-full transition-transform hover:-translate-y-1.5" />
              </a>
            ))}
          </nav>
        </div>
      </section>

      {set.books.length < 5 && (
        <p className="wrap pt-8 text-soft">
          We only kept books we could confirm, so this list is shorter than five.
        </p>
      )}
      {set.swap?.status === "failed" && (
        <div className="wrap pt-8">
          <ErrorNote>{`The swap did not work. ${set.swap.error ?? ""}`}</ErrorNote>
        </div>
      )}

      <div className="wrap">
        {set.books.map((book) => (
          <BookEntry
            key={book.id}
            book={book}
            swapping={swapId === book.id}
            canSwap={!swapId}
            onSwap={() => setSwapping(book)}
            onSaved={reload}
          />
        ))}
      </div>

      <Refine set={set} />

      {swapping && (
        <SwapDialog
          setId={set.id}
          book={swapping}
          onClose={() => setSwapping(null)}
          onStarted={(next) => {
            setData(next);
            setSwapping(null);
            void reloadMe();
          }}
        />
      )}
    </main>
  );
}

function Searching({ stage }: { stage: string }) {
  const now = STAGES.findIndex((s) => s.id === stage);
  return (
    <main className="wrap flex max-w-[44rem] grow flex-col justify-center py-16">
      <Hum label="Looking for your books" />
      <h1 className="mt-6 text-[clamp(2.25rem,6vw,3.5rem)]">Somewhere, a character is in the middle of this too.</h1>
      <ol className="mt-10 border-t border-line" aria-live="polite">
        {STAGES.map((s, i) => (
          <li
            key={s.id}
            aria-current={i === now ? "step" : undefined}
            className={`border-b border-line py-4 text-xl ${i === now ? "pencil" : i < now ? "" : "text-soft opacity-70"}`}
          >
            {s.text}
            {i < now && <span className="ui ml-3 text-soft">done</span>}
          </li>
        ))}
      </ol>
      <p className="mt-6 text-soft">
        This takes a minute or two. You can leave this page. Your books will be waiting on your shelf.
      </p>
    </main>
  );
}

function Failed({ set }: { set: BookSet }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function again() {
    setBusy(true);
    setError("");
    try {
      const next = await api<BookSet>(`/conversations/${set.conversation_id}/recommendations`, "POST", {
        feedback: set.feedback ?? "",
      });
      router.replace(`/books/${next.id}`);
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }
  return (
    <main className="wrap flex max-w-[44rem] grow flex-col justify-center py-16">
      <h1 className="text-[clamp(2.25rem,6vw,3.25rem)]">We did not find them this time</h1>
      <p className="mt-5 text-xl">{set.error}</p>
      <p className="mt-3 text-soft">This search does not count towards your daily limit.</p>
      <div className="mt-8 flex flex-wrap gap-3">
        <button className="btn btn-main" onClick={again} disabled={busy}>
          {busy ? "Starting…" : "Try again"}
        </button>
        <Link href={`/c/${set.conversation_id}`} className="btn btn-line">
          Back to the conversation
        </Link>
      </div>
      {error && <div className="mt-5"><ErrorNote>{error}</ErrorNote></div>}
    </main>
  );
}

function Refine({ set }: { set: BookSet }) {
  const router = useRouter();
  const { me } = useMe();
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const left = me.remaining.searches;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const next = await api<BookSet>(`/conversations/${set.conversation_id}/recommendations`, "POST", {
        feedback,
      });
      router.push(`/books/${next.id}`);
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }

  return (
    <section className="mt-6 border-t border-line bg-shade">
      <form onSubmit={submit} className="wrap max-w-[48rem] py-14">
        <h2 className="text-[clamp(1.75rem,4vw,2.5rem)]">Want five different ones?</h2>
        <label htmlFor="feedback" className="mt-3 block text-soft">
          Say what to change. None of the books above will come back.
        </label>
        <textarea
          id="feedback"
          rows={2}
          maxLength={500}
          required
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          placeholder="Shorter books, and something funnier"
          className="field pencil mt-4 !font-text !text-lg"
        />
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <button className="btn btn-main" disabled={busy || left === 0 || !feedback.trim()}>
            {busy ? "Starting…" : "Find five more"}
          </button>
          <span className="hint">
            {left === 1 ? "1 search left today" : `${left} searches left today`}
          </span>
        </div>
        {error && <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>}
      </form>
    </section>
  );
}
