"use client";

import { useEffect, useState } from "react";
import { DemoNotice, ErrorNote, Hum, ThemeToggle, Wordmark } from "@/components/brand";
import { PasswordField } from "@/components/password-field";
import { api, errorText, useApi } from "@/lib/api";
import { Compare } from "./compare";
import { Keys } from "./keys";
import { LimitsPanel } from "./limits";
import { Models } from "./models";
import { Prompts } from "./prompts";
import { Readers } from "./readers";
import type { Settings } from "./types";
import { UsagePanel } from "./usage";

const TABS = {
  usage: "Usage",
  models: "Models",
  keys: "Keys",
  prompts: "Prompts",
  compare: "Compare models",
  limits: "Limits",
  readers: "Readers",
};
type Tab = keyof typeof TABS;

export function Console() {
  const settings = useApi<Settings>("/experimenter/settings");
  const [tab, setTab] = useState<Tab>("usage");

  useEffect(() => {
    const read = () => {
      const hash = window.location.hash.slice(1);
      if (hash in TABS) setTab(hash as Tab);
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  if (settings.error?.status === 401) return <LogIn onDone={settings.reload} />;
  if (!settings.data) {
    return (
      <main className="grid grow place-items-center p-8">
        {settings.error ? (
          <ErrorNote onRetry={settings.reload}>{settings.error.message}</ErrorNote>
        ) : (
          <Hum label="Opening the console" />
        )}
      </main>
    );
  }

  const data = settings.data;
  const reload = settings.reload;
  return (
    <>
      <DemoNotice />
      <header className="sticky top-0 z-20 border-b border-line bg-paper">
        <div className="wrap flex h-16 items-center justify-between gap-4">
          <div className="flex items-baseline gap-3">
            <Wordmark />
            <span className="ui hidden text-soft sm:inline">Experimenter console</span>
          </div>
          <div className="flex items-center">
            <ThemeToggle />
            <button
              className="btn btn-small"
              onClick={async () => {
                await api("/experimenter/logout", "POST").catch(() => undefined);
                await reload();
              }}
            >
              Log out
            </button>
          </div>
        </div>
        <nav className="wrap [scrollbar-width:none] overflow-x-auto" aria-label="Console sections">
          <ul className="ui flex gap-6">
            {(Object.keys(TABS) as Tab[]).map((id) => (
              <li key={id} className="shrink-0">
                <a
                  href={`#${id}`}
                  aria-current={tab === id ? "page" : undefined}
                  className="flex h-11 items-center border-b-2 border-transparent text-soft hover:text-ink aria-[current]:border-pencil aria-[current]:text-ink"
                >
                  {TABS[id]}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </header>
      <main className="wrap grow py-8">
        {data.storage_is_temporary && (
          <p role="alert" className="ui mb-8 border-2 border-alert p-4 text-alert">
            No Railway volume is attached, so accounts and conversations will be lost at the next
            deploy. Attach a volume with the mount path /data. See Deployment.md.
          </p>
        )}
        <h1 className="sr-only">{TABS[tab]}</h1>
        {tab === "usage" && <UsagePanel />}
        {tab === "models" && <Models settings={data} reload={reload} />}
        {tab === "keys" && <Keys settings={data} reload={reload} />}
        {tab === "prompts" && <Prompts />}
        {tab === "compare" && <Compare settings={data} />}
        {tab === "limits" && <LimitsPanel limits={data.limits} reload={reload} />}
        {tab === "readers" && <Readers />}
      </main>
    </>
  );
}

function LogIn({ onDone }: { onDone: () => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("/experimenter/login", "POST", {
        username: form.get("username"),
        password: form.get("password"),
      });
      await onDone();
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }
  return (
    <main className="wrap flex max-w-[28rem] grow flex-col justify-center py-16">
      <Wordmark />
      <h1 className="mt-10 text-[2.5rem]">Experimenter console</h1>
      <form onSubmit={submit} className="mt-7 space-y-5">
        <div>
          <label className="label" htmlFor="username">Username</label>
          <input id="username" name="username" className="field" autoComplete="username" required />
        </div>
        <PasswordField id="password" name="password" label="Password" autoComplete="current-password" />
        {error && <ErrorNote>{error}</ErrorNote>}
        <button className="btn btn-main w-full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
        <p className="hint">The username and password are set in the backend environment.</p>
      </form>
    </main>
  );
}
