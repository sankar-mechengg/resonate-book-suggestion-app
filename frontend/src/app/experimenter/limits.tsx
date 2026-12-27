"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { Panel, useAction } from "./shared";
import type { Limits } from "./types";

const GROUPS: { title: string; intro: string; fields: [keyof Limits, string][] }[] = [
  {
    title: "Each reader, per day",
    intro: "A day is the last 24 hours. Failed attempts are not counted.",
    fields: [
      ["messages_per_reader", "Messages"],
      ["searches_per_reader", "Book searches"],
      ["swaps_per_reader", "Book swaps"],
    ],
  },
  {
    title: "Everyone together, per day",
    intro: "When either is reached, readers are asked to come back tomorrow. This protects your bill.",
    fields: [
      ["searches_total", "Book searches"],
      ["spend_total_usd", "Estimated AI cost (USD)"],
    ],
  },
];

export function LimitsPanel({ limits, reload }: { limits: Limits; reload: () => Promise<void> }) {
  const [values, setValues] = useState(limits);
  const { run, busy, note } = useAction();
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void run(async () => {
          await api("/experimenter/settings/limits", "PUT", values);
          await reload();
        });
      }}
    >
      {GROUPS.map((group) => (
        <Panel key={group.title} title={group.title} intro={group.intro}>
          <div className="grid max-w-[44rem] gap-5 sm:grid-cols-3">
            {group.fields.map(([key, label]) => (
              <div key={key}>
                <label className="label" htmlFor={key}>{label}</label>
                <input
                  id={key}
                  type="number"
                  min={0}
                  step={key === "spend_total_usd" ? "any" : 1}
                  required
                  className="field"
                  value={Number.isNaN(values[key]) ? "" : values[key]}
                  onChange={(e) => setValues({ ...values, [key]: e.target.valueAsNumber })}
                />
              </div>
            ))}
          </div>
        </Panel>
      ))}
      <div className="flex items-center gap-4">
        <button className="btn btn-main" disabled={busy}>Save limits</button>
        {note}
      </div>
    </form>
  );
}
