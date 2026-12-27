"use client";

import Link from "next/link";
import { ErrorNote, Hum, ThemeToggle, Wordmark } from "@/components/brand";
import { Cover } from "@/components/cover";
import { useApi } from "@/lib/api";
import { whereToGet } from "@/lib/books";
import type { SharedBook } from "@/lib/types";

export function SharedList({ token }: { token: string }) {
  const { data, error, reload } = useApi<{ books: SharedBook[] }>(`/shared/${encodeURIComponent(token)}`);
  return (
    <>
      <div className="bg-cloth text-on-cloth">
        <header className="wrap flex h-20 items-center justify-between">
          <Wordmark />
          <ThemeToggle />
        </header>
        <div className="wrap pt-8 pb-14">
          <h1 className="max-w-[16ch] text-[clamp(2.5rem,6vw,4rem)]">Books that met someone where they were</h1>
          <p className="mt-5 max-w-[36rem] text-xl text-on-cloth-soft">
            A friend shared this list. Resonate chose the books by listening to what was going on in
            their life.
          </p>
        </div>
      </div>
      <main className="wrap grow">
        {!data && (
          <div className="grid place-items-center py-24">
            {error ? (
              <ErrorNote onRetry={error.status === 404 ? undefined : reload}>{error.message}</ErrorNote>
            ) : (
              <Hum label="Opening the list" />
            )}
          </div>
        )}
        <ul>
          {data?.books.map((book) => (
            <li
              key={book.key}
              className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-6 border-b border-line py-10 sm:grid-cols-[9rem_minmax(0,1fr)] sm:gap-10"
            >
              <Cover book={book} className="w-full self-start" />
              <div className="max-w-[42rem]">
                <h2 className="text-[clamp(1.75rem,4vw,2.5rem)]">{book.title}</h2>
                <p className="mt-1">
                  {book.author}
                  <span className="text-soft">{book.year ? `, ${book.year}` : ""} · {book.kind}</span>
                </p>
                <p className="mt-4">{book.about}</p>
                <p className="ui mt-4 flex flex-wrap gap-x-5">
                  {whereToGet(book).map((link) => (
                    <a key={link.name} href={link.url} target="_blank" rel="noreferrer" className="link py-1.5">
                      {link.name}
                    </a>
                  ))}
                </p>
              </div>
            </li>
          ))}
        </ul>
      </main>
      <footer className="wrap flex flex-wrap items-center justify-between gap-5 py-12">
        <p className="font-display text-2xl">What would your five be?</p>
        <Link href="/join" className="btn btn-main">Find my five books</Link>
      </footer>
    </>
  );
}
