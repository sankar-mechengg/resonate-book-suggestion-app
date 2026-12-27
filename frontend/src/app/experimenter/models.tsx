"use client";

import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { Panel, Toggle, useAction } from "./shared";
import {
  PROVIDERS,
  providerName,
  seconds,
  usd,
  type AISettings,
  type ModelChoice,
  type ProviderId,
  type Settings,
} from "./types";

type Role = "chat" | "search";

export function Models({ settings, reload }: { settings: Settings; reload: () => Promise<void> }) {
  const [ai, setAi] = useState(settings.ai);
  const { run, busy, note } = useAction();
  const changed = JSON.stringify(ai) !== JSON.stringify(settings.ai);

  function save() {
    return run(async () => {
      await api<AISettings>("/experimenter/settings/ai", "PUT", ai);
      await reload();
    });
  }

  return (
    <>
      <Panel
        title="Conversation"
        intro="Talks with the reader. Quick, warm models work best. Models are tried from top to bottom."
      >
        <ModelList role="chat" ai={ai} setAi={setAi} settings={settings} />
      </Panel>
      <Panel
        title="Book search and matching"
        intro="Searches the web and writes the recommendations. Strong reasoning models work best here."
      >
        <ModelList role="search" ai={ai} setAi={setAi} settings={settings} />
      </Panel>
      <Panel title="Behaviour">
        <Toggle
          label="If a model fails, try the next one automatically"
          checked={ai.fallback_enabled}
          onChange={(fallback_enabled) => setAi({ ...ai, fallback_enabled })}
        />
        <p className="hint mt-1">
          {ai.fallback_enabled
            ? "Models without an API key are skipped."
            : "Only the first switched-on model in each list is used."}
        </p>
        <div className="mt-5 max-w-60">
          <label className="label" htmlFor="searches">Web searches per book search</label>
          <input
            id="searches"
            type="number"
            min={1}
            max={20}
            className="field"
            value={ai.max_web_searches}
            onChange={(e) => setAi({ ...ai, max_web_searches: Number(e.target.value) })}
          />
        </div>
      </Panel>
      <div className="sticky bottom-0 flex flex-wrap items-center gap-4 border-t border-line bg-paper py-4">
        <button className="btn btn-main" onClick={save} disabled={busy || !changed}>Save models</button>
        {changed && (
          <button className="btn btn-line" onClick={() => setAi(settings.ai)} disabled={busy}>Undo changes</button>
        )}
        {!changed && note}
        {changed && <span className="hint">You have unsaved changes.</span>}
        {changed && note}
      </div>
    </>
  );
}

function ModelList({
  role,
  ai,
  setAi,
  settings,
}: {
  role: Role;
  ai: AISettings;
  setAi: (ai: AISettings) => void;
  settings: Settings;
}) {
  const list = ai[role];
  const setList = (next: ModelChoice[]) => setAi({ ...ai, [role]: next });
  const update = (i: number, change: Partial<ModelChoice>) =>
    setList(list.map((c, j) => (j === i ? { ...c, ...change } : c)));
  const move = (i: number, by: number) => {
    const next = [...list];
    [next[i], next[i + by]] = [next[i + by], next[i]];
    setList(next);
  };

  return (
    <>
      <ol className="border-t border-line">
        {list.map((choice, i) => {
          const key = settings.keys.find((k) => k.name === choice.provider);
          const hasKey = !!key?.hint || key?.source === "environment" || key?.source === "console";
          const price = settings.prices[choice.provider][choice.model];
          const id = `${role}-${i}`;
          return (
            <li key={i} className="border-b border-line py-4">
              <div className="grid items-end gap-3 md:grid-cols-[12rem_minmax(0,1fr)_auto]">
                <div>
                  <label className="hint mb-1 block" htmlFor={`${id}-provider`}>Provider</label>
                  <select
                    id={`${id}-provider`}
                    className="field"
                    value={choice.provider}
                    onChange={(e) => {
                      const provider = e.target.value as ProviderId;
                      update(i, { provider, model: settings.suggested_models[provider][0] });
                    }}
                  >
                    {Object.entries(PROVIDERS).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="hint mb-1 block" htmlFor={`${id}-model`}>Model (pick or type any model name)</label>
                  <input
                    id={`${id}-model`}
                    className="field"
                    list={`models-${choice.provider}`}
                    value={choice.model}
                    onChange={(e) => update(i, { model: e.target.value })}
                    spellCheck={false}
                  />
                </div>
                <div className="flex">
                  <IconButton label="Move up" disabled={i === 0} onClick={() => move(i, -1)} icon={ArrowUp} />
                  <IconButton label="Move down" disabled={i === list.length - 1} onClick={() => move(i, 1)} icon={ArrowDown} />
                  <IconButton label="Remove" disabled={list.length === 1} onClick={() => setList(list.filter((_, j) => j !== i))} icon={Trash2} />
                </div>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-x-6 gap-y-1">
                <Toggle label="On" checked={choice.enabled} onChange={(enabled) => update(i, { enabled })} />
                <TestButton choice={choice} />
                <span className="hint">
                  {!hasKey && <span className="text-alert">No API key yet. </span>}
                  {price ? `$${price[0]} in, $${price[1]} out per million tokens` : "Price unknown, counted at a high rate"}
                </span>
              </div>
            </li>
          );
        })}
      </ol>
      <button
        className="btn btn-line btn-small mt-4 min-h-11"
        disabled={list.length >= 12}
        onClick={() =>
          setList([...list, { provider: "openrouter", model: settings.suggested_models.openrouter[0], enabled: true }])
        }
      >
        <Plus className="size-4" aria-hidden /> Add a model
      </button>
      {(Object.keys(PROVIDERS) as ProviderId[]).map((p) => (
        <datalist key={p} id={`models-${p}`}>
          {settings.suggested_models[p].map((m) => (
            <option key={m} value={m} />
          ))}
        </datalist>
      ))}
    </>
  );
}

function IconButton({
  label,
  icon: Icon,
  ...props
}: { label: string; icon: typeof ArrowUp } & React.ComponentProps<"button">) {
  return (
    <button
      type="button"
      className="grid size-11 place-items-center text-soft hover:text-ink disabled:opacity-30"
      aria-label={label}
      title={label}
      {...props}
    >
      <Icon className="size-5" aria-hidden />
    </button>
  );
}

export function TestButton({ choice }: { choice: Pick<ModelChoice, "provider" | "model"> }) {
  const [state, setState] = useState<{ ok?: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  async function test() {
    setBusy(true);
    setState(null);
    try {
      const r = await api<{ ok: boolean; message: string; latency_ms?: number; cost_usd?: number }>(
        "/experimenter/test-model",
        "POST",
        { provider: choice.provider, model: choice.model },
      );
      setState({
        ok: r.ok,
        text: r.ok ? `Works, ${seconds(r.latency_ms ?? 0)}, ${usd(r.cost_usd ?? 0)}` : r.message,
      });
    } catch (reason) {
      setState({ ok: false, text: errorText(reason) });
    }
    setBusy(false);
  }
  return (
    <span className="ui inline-flex flex-wrap items-center gap-3">
      <button type="button" className="link min-h-11" onClick={test} disabled={busy} title={`Test ${providerName(choice.provider)}`}>
        {busy ? "Testing…" : "Test"}
      </button>
      {state && <span role="status" className={state.ok ? "text-good" : "text-alert"}>{state.text}</span>}
    </span>
  );
}
