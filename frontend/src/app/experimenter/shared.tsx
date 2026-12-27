"use client";

import { useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { errorText, useApi } from "@/lib/api";

export function Panel({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="border-t border-ink py-7 [h1+&]:border-0 [h1+&]:pt-0">
      <h2 className="text-[1.75rem]">{title}</h2>
      {intro && <p className="hint mt-1.5 max-w-[46rem]">{intro}</p>}
      <div className="mt-5">{children}</div>
    </section>
  );
}

/** Loads a console resource and hides the loading and error states. */
export function Loaded<T>({
  path,
  polling,
  children,
}: {
  path: string;
  polling?: (data: T) => boolean;
  children: (data: T, reload: () => Promise<void>) => React.ReactNode;
}) {
  const { data, error, reload } = useApi<T>(`/experimenter${path}`, { polling });
  if (!data) {
    return (
      <div className="py-12">
        {error ? <ErrorNote onRetry={reload}>{error.message}</ErrorNote> : <Hum label="Loading" />}
      </div>
    );
  }
  return children(data, reload);
}

/** Runs one action at a time and reports how it went. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  async function run(action: () => Promise<unknown>, message = "Saved") {
    setBusy(true);
    setError("");
    setDone("");
    try {
      await action();
      setDone(message);
    } catch (reason) {
      setError(errorText(reason));
    }
    setBusy(false);
  }
  const note = error ? (
    <ErrorNote>{error}</ErrorNote>
  ) : done ? (
    <span role="status" className="ui text-good">{done}</span>
  ) : null;
  return { run, busy, note };
}

export function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="ui inline-flex min-h-11 cursor-pointer items-center gap-3">
      <input
        type="checkbox"
        role="switch"
        className="peer sr-only"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="relative h-6 w-10 shrink-0 rounded-full bg-line transition-colors peer-checked:bg-pencil peer-focus-visible:outline-2 peer-focus-visible:outline-offset-3 peer-focus-visible:outline-pencil after:absolute after:top-1 after:left-1 after:size-4 after:rounded-full after:bg-leaf after:transition-transform peer-checked:after:translate-x-4" />
      {label}
    </label>
  );
}
