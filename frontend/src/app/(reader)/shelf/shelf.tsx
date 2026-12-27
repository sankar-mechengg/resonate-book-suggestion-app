"use client";

import { Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { Cover } from "@/components/cover";
import { useMe } from "@/components/reader-shell";
import { api, errorText, useApi } from "@/lib/api";
import { formatDate, whereToGet } from "@/lib/books";
import type { ConversationSummary, ShelfItem, ShelfStatus } from "@/lib/types";

const STATUS: Record<ShelfStatus, string> = {
  want: "Want to read",
  reading: "Reading",
  finished: "Finished",
};

export function Shelf() {
  const { me } = useMe();
  const talks = useApi<ConversationSummary[]>("/conversations");
  const list = useApi<ShelfItem[]>("/reading-list");
  const [error, setError] = useState("");

  async function attempt(action: () => Promise<unknown>, after: () => Promise<void>) {
    setError("");
    try {
      await action();
    } catch (reason) {
      setError(errorText(reason));
    }
    await after();
  }

  const loadError = talks.error ?? list.error;
  if (!talks.data || !list.data) {
    return (
      <main className="grid grow place-items-center p-8">
        {loadError ? (
          <ErrorNote onRetry={() => void Promise.all([talks.reload(), list.reload()])}>{loadError.message}</ErrorNote>
        ) : (
          <Hum label="Opening your shelf" />
        )}
      </main>
    );
  }

  if (talks.data.length === 0 && list.data.length === 0) {
    return (
      <main className="wrap flex max-w-[44rem] grow flex-col justify-center py-16">
        <h1 className="text-[clamp(2.5rem,7vw,4rem)]">Your shelf is waiting, {me.name}</h1>
        <p className="mt-5 text-xl text-soft">
          Conversations and saved books will live here. It starts with four quick questions.
        </p>
        <Link href="/begin" className="btn btn-main mt-8 self-start">
          Start your first conversation
        </Link>
      </main>
    );
  }

  return (
    <main className="wrap grow py-10 sm:py-14">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <h1 className="text-[clamp(2.5rem,6vw,3.75rem)]">Your shelf</h1>
        <Link href="/begin" className="btn btn-main">
          New conversation
        </Link>
      </div>
      {error && <div className="mt-5"><ErrorNote>{error}</ErrorNote></div>}

      <section className="mt-10" aria-labelledby="list-title">
        <h2 id="list-title" className="border-b border-ink pb-3 text-3xl">Reading list</h2>
        {list.data.length === 0 ? (
          <p className="py-6 text-soft">Nothing saved yet. Use “Save to my list” on any book you like.</p>
        ) : (
          <ul className="grid gap-x-8 gap-y-10 pt-8 sm:grid-cols-2 lg:grid-cols-3">
            {list.data.map(({ id, status, book }) => (
              <li key={id} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-5">
                <Cover book={book} className="w-full self-start" />
                <div className="flex flex-col items-start">
                  <h3 className="text-2xl">{book.title}</h3>
                  <p className="ui mt-1 text-soft">{book.author}</p>
                  <label className="sr-only" htmlFor={`status-${id}`}>Reading status of {book.title}</label>
                  <select
                    id={`status-${id}`}
                    className="field mt-3 min-h-11 w-auto py-1 text-[0.9375rem]"
                    value={status}
                    onChange={(e) =>
                      attempt(() => api(`/reading-list/${id}`, "PATCH", { status: e.target.value }), list.reload)
                    }
                  >
                    {Object.entries(STATUS).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                  <p className="ui mt-2 flex gap-4">
                    <a className="link py-1.5" href={whereToGet(book)[0].url} target="_blank" rel="noreferrer">
                      Find a copy
                    </a>
                    <button
                      className="link py-1.5"
                      onClick={() =>
                        attempt(
                          () => api(`/reading-list/by-key/${encodeURIComponent(book.key)}`, "DELETE"),
                          list.reload,
                        )
                      }
                    >
                      Remove
                    </button>
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-16" aria-labelledby="talks-title">
        <h2 id="talks-title" className="border-b border-ink pb-3 text-3xl">Conversations</h2>
        <ul>
          {talks.data.map((talk) => (
            <li key={talk.id} className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b border-line py-6">
              <div className="min-w-0 flex-[1_1_16rem]">
                <h3 className="text-2xl">
                  <Link href={`/c/${talk.id}`} className="hover:text-pencil">{talk.title}</Link>
                </h3>
                <p className="ui mt-1 text-soft">{formatDate(talk.updated_at)}</p>
              </div>
              {talk.set_id && (
                <Link
                  href={`/books/${talk.set_id}`}
                  className="flex gap-2"
                  aria-label={`See the books from ${talk.title}`}
                >
                  {talk.books.map((book) => (
                    <Cover key={book.key} book={book} className="w-12 sm:w-14" />
                  ))}
                </Link>
              )}
              <button
                className="ml-auto grid size-11 place-items-center text-soft hover:text-alert"
                aria-label={`Delete ${talk.title}`}
                onClick={() => {
                  if (confirm(`Delete “${talk.title}” and its books? This cannot be undone.`)) {
                    void attempt(() => api(`/conversations/${talk.id}`, "DELETE"), talks.reload);
                  }
                }}
              >
                <Trash2 className="size-5" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
