"use client";

import { Check, Copy, Share2 } from "lucide-react";
import { useRef, useState } from "react";
import { ErrorNote } from "@/components/brand";
import { api, errorText } from "@/lib/api";
import type { BookSet } from "@/lib/types";

export function ShareButton({ set, onChange }: { set: BookSet; onChange: (set: BookSet) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const url = set.share_token ? `${window.location.origin}/s/${set.share_token}` : "";

  async function change(method: "POST" | "DELETE") {
    setBusy(true);
    setError("");
    setCopied(false);
    try {
      onChange(await api<BookSet>(`/recommendations/${set.id}/share`, method));
    } catch (reason) {
      setError(errorText(reason));
    }
    setBusy(false);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setError("Copying was blocked. Select the link and copy it yourself.");
    }
  }

  return (
    <>
      <button className="btn btn-paper" onClick={() => dialog.current?.showModal()}>
        <Share2 className="size-4" aria-hidden />
        Share this list
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="share-title"
        className="w-[min(32rem,calc(100vw-2rem))] rounded-[4px] bg-paper p-6 text-ink sm:p-8"
      >
        <h2 id="share-title" className="text-3xl">Share this list</h2>
        <p className="mt-3">
          Anyone with the link sees the books and what they are about. They never see your
          conversation, your name, or why these books were chosen for you.
        </p>
        {url && (
          <div className="mt-5 flex gap-2">
            <label htmlFor="share-url" className="sr-only">Link</label>
            <input id="share-url" className="field" readOnly value={url} onFocus={(e) => e.target.select()} />
            <button className="btn btn-main shrink-0" onClick={copy}>
              {copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        )}
        {error && <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>}
        <div className="mt-6 flex flex-wrap gap-3">
          {url ? (
            <button className="btn btn-line" onClick={() => change("DELETE")} disabled={busy}>
              Stop sharing
            </button>
          ) : (
            <button className="btn btn-main" onClick={() => change("POST")} disabled={busy}>
              {busy ? "Creating…" : "Create a link"}
            </button>
          )}
          <button className="btn btn-line" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </div>
      </dialog>
    </>
  );
}
