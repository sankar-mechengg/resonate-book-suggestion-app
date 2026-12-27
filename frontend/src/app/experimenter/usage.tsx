"use client";

import { useState } from "react";
import { Loaded, Panel } from "./shared";
import { count, providerName, seconds, usd, when, type Usage } from "./types";

const TASKS: Record<string, string> = {
  chat: "Conversation",
  research: "Web research",
  matching: "Matching",
  "swap-research": "Swap: research",
  "swap-matching": "Swap: matching",
  "compare-research": "Compare: research",
  "compare-matching": "Compare: matching",
  test: "Connection test",
};

export function UsagePanel() {
  const [days, setDays] = useState(7);
  return (
    <>
      <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label="Period">
        {[1, 7, 30, 90].map((d) => (
          <button
            key={d}
            className="btn btn-line btn-small aria-pressed:border-pencil aria-pressed:bg-pencil-wash aria-pressed:text-pencil"
            aria-pressed={d === days}
            onClick={() => setDays(d)}
          >
            {d === 1 ? "Last 24 hours" : `Last ${d} days`}
          </button>
        ))}
      </div>
      <Loaded<Usage> path={`/usage?days=${days}`}>{(usage) => <Report usage={usage} />}</Loaded>
    </>
  );
}

function Report({ usage }: { usage: Usage }) {
  const { totals, activity } = usage;
  const figures = [
    [usd(totals.cost_usd), "estimated cost"],
    [count(activity.searches), "book searches"],
    [count(activity.messages), "messages"],
    [count(activity.readers), "readers in total"],
    [totals.calls ? seconds(totals.avg_latency_ms) : "–", "average reply time"],
    [`${count(totals.errors)} / ${count(totals.fallbacks)}`, "failed calls / rescued by fallback"],
  ];
  const highest = Math.max(...usage.by_day.map((d) => d.cost_usd), 0);
  return (
    <>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-7 pb-9 sm:grid-cols-3 lg:grid-cols-6">
        {figures.map(([value, label]) => (
          <div key={label} className="flex flex-col-reverse justify-end">
            <dt className="hint">{label}</dt>
            <dd className="font-display text-4xl leading-tight">{value}</dd>
          </div>
        ))}
      </dl>

      {totals.calls === 0 ? (
        <Panel title="No AI calls in this period">
          <p className="ui text-soft">Calls appear here as soon as a reader starts a conversation.</p>
        </Panel>
      ) : (
        <>
          <Panel title="Cost by day" intro="Days are in UTC.">
            <ul className="ui space-y-2">
              {usage.by_day.map((d) => (
                <li key={d.day} className="grid grid-cols-[5.5rem_minmax(0,1fr)_8.5rem] items-center gap-3 tabular-nums">
                  <span className="text-soft">{d.day}</span>
                  <span className="h-3">
                    <span
                      className="block h-full min-w-px rounded-r-[2px] bg-pencil"
                      style={{ width: highest ? `${(d.cost_usd / highest) * 100}%` : 0 }}
                    />
                  </span>
                  <span className="text-right">
                    {usd(d.cost_usd)} <span className="text-soft">· {count(d.calls)} calls</span>
                  </span>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel title="By model">
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th className="num">Calls</th>
                    <th className="num">Failed</th>
                    <th className="num">Tokens in</th>
                    <th className="num">Tokens out</th>
                    <th className="num">Searches</th>
                    <th className="num">Reply time</th>
                    <th className="num">Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {usage.by_model.map((m) => (
                    <tr key={m.provider + m.model}>
                      <td>
                        {m.model}
                        <span className="block text-soft">{providerName(m.provider)}</span>
                      </td>
                      <td className="num">{count(m.calls)}</td>
                      <td className="num">{count(m.errors)}</td>
                      <td className="num">{count(m.input_tokens)}</td>
                      <td className="num">{count(m.output_tokens)}</td>
                      <td className="num">{count(m.web_searches)}</td>
                      <td className="num">{m.avg_latency_ms ? seconds(m.avg_latency_ms) : "–"}</td>
                      <td className="num">{usd(m.cost_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            title="Latest calls"
            intro="Costs are estimates from list prices, except OpenRouter, which reports the real charge. Models with no known price are counted at a high rate, marked “assumed”."
          >
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>When</th>
                    <th>Reader</th>
                    <th>Task</th>
                    <th>Model</th>
                    <th>Result</th>
                    <th className="num">Time</th>
                    <th className="num">Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {usage.recent.map((c) => (
                    <tr key={c.id}>
                      <td className="whitespace-nowrap">{when(c.created_at)}</td>
                      <td>{c.reader ?? "–"}</td>
                      <td className="whitespace-nowrap">{TASKS[c.task] ?? c.task}</td>
                      <td>{c.model}</td>
                      <td className="min-w-40">
                        {c.status === "error" ? (
                          <span className="text-alert">{c.error}</span>
                        ) : c.fallback_index > 0 ? (
                          `Fallback ${c.fallback_index}`
                        ) : (
                          "OK"
                        )}
                      </td>
                      <td className="num whitespace-nowrap">{seconds(c.latency_ms)}</td>
                      <td className="num whitespace-nowrap">
                        {usd(c.cost_usd)}
                        {c.cost_basis === "assumed" && <span className="block text-soft">assumed</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </>
  );
}
