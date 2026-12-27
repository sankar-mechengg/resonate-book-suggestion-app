"use client";

import { useEffect, useRef, useState } from "react";
import { ErrorNote } from "@/components/brand";
import { useMe } from "@/components/reader-shell";
import { api, errorText } from "@/lib/api";
import type { BookSet, SetBook } from "@/lib/types";

const REASONS = [
  "I have already read it",
  "Too heavy for me right now",
  "Too close to home",
  "I want something more hopeful",
  "Not my kind of book",
];

export function SwapDialog({
  setId,
  book,
  onClose,
  onStarted,
}: {
  setId: string;
  book: SetBook;
  onClose: () => void;
  onStarted: (set: BookSet) => void;
}) {
  const { me } = useMe();
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [detail, setDetail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const text = [reason, detail.trim()].filter(Boolean).join(". ");

  useEffect(() => dialog.current?.showModal(), []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onStarted(
        await api<BookSet>(`/recommendations/${setId}/books/${book.id}/swap`, "POST", { reason: text }),
      );
    } catch (problem) {
      setError(errorText(problem));
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="swap-title"
      className="w-[min(34rem,calc(100vw-2rem))] rounded-[4px] bg-paper p-6 sm:p-8"
    >
      <form onSubmit={submit}>
        <h2 id="swap-title" className="text-3xl">
          Swap {book.title}
        </h2>
        <p className="mt-2 text-soft">Why is it not the one? The reason shapes what comes next.</p>
        <fieldset className="mt-5 grid gap-2">
          <legend className="sr-only">Reason</legend>
          {REASONS.map((r) => (
            <label key={r} className="choice min-h-11 py-1.5 text-base">
              <input
                type="radio"
                name="reason"
                className="sr-only"
                checked={reason === r}
                onChange={() => setReason(r)}
              />
              {r}
            </label>
          ))}
        </fieldset>
        <label htmlFor="swap-detail" className="sr-only">
          In your own words
        </label>
        <input
          id="swap-detail"
          className="field pencil mt-3 !font-text"
          maxLength={200}
          placeholder="Or say it in your own words"
          value={detail}
          onChange={(e) => setDetail(e.target.value)}
        />
        {error && <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>}
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <button className="btn btn-main" disabled={!text || busy || me.remaining.swaps === 0}>
            {busy ? "Starting…" : "Find another"}
          </button>
          <button type="button" className="btn btn-line" onClick={() => dialog.current?.close()}>
            Keep it
          </button>
          <span className="hint">{me.remaining.swaps} swaps left today</span>
        </div>
      </form>
    </dialog>
  );
}
