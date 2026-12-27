"use client";

import { Bookmark, BookmarkCheck, Repeat2 } from "lucide-react";
import { Fragment, useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { Cover } from "@/components/cover";
import { api, errorText } from "@/lib/api";
import { HEAVINESS, whereToGet } from "@/lib/books";
import type { Book, SetBook } from "@/lib/types";

export function BookEntry({
  book,
  swapping,
  canSwap,
  onSwap,
  onSaved,
}: {
  book: SetBook;
  swapping: boolean;
  canSwap: boolean;
  onSwap: () => void;
  onSaved: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function toggleSaved() {
    setBusy(true);
    setError("");
    try {
      if (book.saved) {
        await api(`/reading-list/by-key/${encodeURIComponent(book.key)}`, "DELETE");
      } else {
        await api("/reading-list", "POST", { book_id: book.id });
      }
      await onSaved();
    } catch (reason) {
      setError(errorText(reason));
    }
    setBusy(false);
  }

  if (swapping) {
    return (
      <article id={book.id} className="border-b border-line py-16 last:border-0">
        <Hum label={`Finding something to replace ${book.title}`} />
      </article>
    );
  }

  const SaveIcon = book.saved ? BookmarkCheck : Bookmark;
  return (
    <article
      id={book.id}
      className="settle grid gap-x-14 gap-y-8 border-b border-line py-12 last:border-0 md:grid-cols-[13rem_minmax(0,1fr)] lg:grid-cols-[17rem_minmax(0,1fr)] lg:py-16"
    >
      <div className="grid grid-cols-[8.5rem_minmax(0,1fr)] items-end gap-6 md:block">
        <Cover book={book} className="w-full" />
        <div className="md:mt-7">
          <Resonance book={book} />
        </div>
      </div>

      <div>
        <h2 className="text-[clamp(2rem,4.5vw,3rem)]">{book.title}</h2>
        <p className="mt-2 text-xl">
          {book.author}
          <span className="text-soft">
            {book.year ? `, ${book.year}` : ""} · {book.kind}
          </span>
        </p>
        <p className="mt-6 max-w-[42rem] text-xl leading-relaxed">{book.about}</p>

        <div className="mt-8 grid max-w-[48rem] gap-x-10 gap-y-6 sm:grid-cols-[3fr_2fr]">
          <div>
            <h3 className="text-2xl">How it meets your life</h3>
            <p className="mt-2">{book.relevance}</p>
          </div>
          <div>
            <h3 className="text-2xl">Why now</h3>
            <p className="mt-2">{book.why_now}</p>
          </div>
        </div>

        {book.parallels.length > 0 && <FacingPages book={book} />}

        <dl className="ui mt-6 flex flex-wrap gap-x-8 gap-y-2">
          <div>
            <dt className="inline text-soft">Mood: </dt>
            <dd className="inline">{HEAVINESS[book.heaviness]}</dd>
          </div>
          {book.content_note && (
            <div>
              <dt className="inline text-soft">Good to know: </dt>
              <dd className="inline">{book.content_note}</dd>
            </div>
          )}
          {!book.verified && (
            <div className="text-alert">
              The library catalogues could not be reached, so please check this one exists.
            </div>
          )}
        </dl>

        <div className="mt-7 flex flex-wrap gap-3">
          <button className="btn btn-main" onClick={toggleSaved} disabled={busy} aria-pressed={book.saved}>
            <SaveIcon className="size-4" aria-hidden />
            {book.saved ? "On your list" : "Save to my list"}
          </button>
          <button className="btn btn-line" onClick={onSwap} disabled={!canSwap}>
            <Repeat2 className="size-4" aria-hidden />
            Swap this book
          </button>
        </div>
        {error && <div className="mt-3"><ErrorNote>{error}</ErrorNote></div>}

        <p className="ui mt-6 flex flex-wrap gap-x-5 gap-y-1">
          <span className="py-1.5 text-soft">Find a copy:</span>
          {whereToGet(book).map((link) => (
            <a key={link.name} href={link.url} target="_blank" rel="noreferrer" className="link py-1.5">
              {link.name}
            </a>
          ))}
        </p>
        {book.sources.length > 0 && (
          <p className="ui mt-1 flex flex-wrap gap-x-5 gap-y-1">
            <span className="py-1.5 text-soft">Sources used:</span>
            {book.sources.map((source) => (
              <a key={source.url} href={source.url} target="_blank" rel="noreferrer" className="link py-1.5">
                {source.title}
              </a>
            ))}
          </p>
        )}
      </div>
    </article>
  );
}

function Resonance({ book }: { book: Book }) {
  const rows = [
    ["Events", book.scores.events],
    ["Feelings", book.scores.feelings],
    ["Character", book.scores.character],
  ] as const;
  return (
    <div title="The AI's own estimate of how closely this book matches what you shared">
      <p className="flex items-baseline gap-2">
        <span className="font-display text-5xl leading-none">{book.match}%</span>
        <span className="ui text-soft">resonance</span>
      </p>
      <dl className="ui mt-4 grid grid-cols-[auto_1fr] items-center gap-x-3 gap-y-1.5">
        {rows.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-soft">{name}</dt>
            <dd className="h-1.5 rounded bg-shade">
              <span className="block h-full rounded bg-pencil" style={{ width: `${value}%` }} />
              <span className="sr-only">{value} out of 100</span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function FacingPages({ book }: { book: Book }) {
  const them = book.main_character || "Their story";
  return (
    <div className="spread mt-9 max-w-[52rem] border border-line text-lg leading-snug">
      <h3 className="ui verso hidden px-8 pt-6 text-soft sm:block">Your life</h3>
      <h3 className="ui recto hidden px-8 pt-6 text-soft sm:block">{them}</h3>
      {book.parallels.map((p) => (
        <Fragment key={p.yours}>
          <p className="verso px-5 pt-5 sm:px-8 sm:pb-3">
            <span className="ui block pb-1 text-soft sm:sr-only">You</span>
            <span className="pencil">{p.yours}</span>
          </p>
          <p className="recto border-line px-5 pt-3 pb-5 not-last:border-b sm:border-0! sm:px-8 sm:pt-5 sm:pb-3">
            <span className="ui block pb-1 text-soft sm:sr-only">{them}</span>
            {p.theirs}
          </p>
        </Fragment>
      ))}
      <span className="verso hidden h-4 sm:block" />
      <span className="recto hidden h-4 sm:block" />
    </div>
  );
}
