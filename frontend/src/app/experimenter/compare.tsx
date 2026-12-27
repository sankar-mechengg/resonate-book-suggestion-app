"use client";

import { Plus, X } from "lucide-react";
import { useState } from "react";
import { Hum } from "@/components/brand";
import { api } from "@/lib/api";
import { Loaded, Panel, useAction } from "./shared";
import { PROVIDERS, seconds, usd, when, type Comparison, type ProviderId, type Settings } from "./types";

const SAMPLE =
  "A 34-year-old engineer who moved from Chennai to Berlin eight months ago for a job they fought hard to get. The work is good. The evenings are silent. Their parents are ageing, every call ends with 'when are you coming home', and they feel proud and guilty in the same breath. They want to feel less alone, and maybe a little braver. They like novels and memoirs, nothing too bleak.";

export function Compare({ settings }: { settings: Settings }) {
  const [profile, setProfile] = useState(SAMPLE);
  const [models, setModels] = useState(() =>
    settings.ai.search.filter((c) => c.enabled).slice(0, 2).map(({ provider, model }) => ({ provider, model })),
  );
  const { run, busy, note } = useAction();
  const update = (i: number, change: Partial<(typeof models)[number]>) =>
    setModels(models.map((m, j) => (j === i ? { ...m, ...change } : m)));

  return (
    <Loaded<Comparison[]> path="/comparisons" polling={(list) => list.some((c) => c.status === "running")}>
      {(comparisons, reload) => (
        <>
          <Panel
            title="Same reader, different models"
            intro="Each model does the full book search on its own, without fallback. Every run costs about as much as one real book search per model."
          >
            <label className="label" htmlFor="profile">About the reader</label>
            <textarea
              id="profile"
              rows={5}
              className="field"
              maxLength={6000}
              value={profile}
              onChange={(e) => setProfile(e.target.value)}
            />
            <ul className="mt-5 space-y-3">
              {models.map((m, i) => (
                <li key={i} className="grid grid-cols-[minmax(0,1fr)_2.75rem] gap-x-2 gap-y-2 sm:grid-cols-[12rem_minmax(0,1fr)_2.75rem]">
                  <select
                    aria-label={`Provider ${i + 1}`}
                    className="field"
                    value={m.provider}
                    onChange={(e) => {
                      const provider = e.target.value as ProviderId;
                      update(i, { provider, model: settings.suggested_models[provider][0] });
                    }}
                  >
                    {Object.entries(PROVIDERS).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                  <input
                    aria-label={`Model ${i + 1}`}
                    className="field max-sm:order-last max-sm:col-span-2"
                    list={`compare-${m.provider}`}
                    value={m.model}
                    onChange={(e) => update(i, { model: e.target.value })}
                    spellCheck={false}
                  />
                  <button
                    className="grid size-11 place-items-center text-soft hover:text-ink disabled:opacity-30"
                    aria-label={`Remove model ${i + 1}`}
                    disabled={models.length === 1}
                    onClick={() => setModels(models.filter((_, j) => j !== i))}
                  >
                    <X className="size-5" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            {(Object.keys(PROVIDERS) as ProviderId[]).map((p) => (
              <datalist key={p} id={`compare-${p}`}>
                {settings.suggested_models[p].map((m) => <option key={m} value={m} />)}
              </datalist>
            ))}
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button
                className="btn btn-main"
                disabled={busy || profile.trim().length < 40 || comparisons.some((c) => c.status === "running")}
                onClick={() =>
                  run(async () => {
                    await api("/experimenter/comparisons", "POST", { profile, models });
                    await reload();
                  }, "Started")
                }
              >
                Compare
              </button>
              <button
                className="btn btn-line"
                disabled={models.length >= 4}
                onClick={() => setModels([...models, { provider: "openai", model: settings.suggested_models.openai[0] }])}
              >
                <Plus className="size-4" aria-hidden /> Add a model
              </button>
              {note}
            </div>
          </Panel>
          {comparisons.map((c, i) => (
            <details key={c.id} open={i === 0} className="border-t border-ink py-5">
              <summary className="ui">
                <span className="font-semibold">{when(c.created_at)}</span>{" "}
                <span className="text-soft">{c.results.map((r) => r.model).join(" · ")}</span>
              </summary>
              <p className="mt-3 max-w-[50rem] text-base text-soft">{c.profile}</p>
              <div className="mt-5 grid gap-x-8 gap-y-10 md:grid-cols-[repeat(auto-fit,minmax(17rem,1fr))]">
                {c.results.map((r, j) => (
                  <section key={j}>
                    <h3 className="text-xl break-words">{r.model}</h3>
                    {r.latency_ms !== undefined && (
                      <p className="hint mt-1">{seconds(r.latency_ms)}, {usd(r.cost_usd ?? 0)}</p>
                    )}
                    {r.status === "running" && <div className="mt-4"><Hum label="Searching" /></div>}
                    {r.status === "failed" && <p className="ui mt-3 text-alert">{r.error}</p>}
                    {r.portrait && <p className="mt-3 text-base italic">{r.portrait}</p>}
                    <ol className="mt-3">
                      {r.books?.map((b) => (
                        <li key={b.key} className="border-t border-line py-3 text-base">
                          <span className="flex justify-between gap-3">
                            <strong className="font-semibold">{b.title}</strong>
                            <span className="ui tabular-nums">{b.match}%</span>
                          </span>
                          <span className="ui text-soft">{b.author}{b.verified ? "" : " (not checked)"}</span>
                          <span className="mt-1 block text-[0.9375rem] leading-snug">{b.relevance}</span>
                        </li>
                      ))}
                    </ol>
                  </section>
                ))}
              </div>
            </details>
          ))}
        </>
      )}
    </Loaded>
  );
}
