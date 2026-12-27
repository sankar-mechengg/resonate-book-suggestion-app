"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/books";
import { Loaded, Panel, useAction } from "./shared";
import { usd, when, type ReaderConversation, type ReaderRow } from "./types";

export function Readers() {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <Loaded<ReaderRow[]> path="/readers">
      {(readers, reload) => {
        const reader = readers.find((r) => r.id === open);
        if (reader) return <ReaderPage reader={reader} reload={reload} onBack={() => setOpen(null)} />;
        return (
          <Panel
            title={readers.length === 1 ? "1 reader" : `${readers.length} readers`}
            intro="Readers agreed at sign-up that you can read their conversations. Please treat them with care."
          >
            {readers.length === 0 ? (
              <p className="ui text-soft">Nobody has signed up yet. Share your secret key to invite the first reader.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Reader</th>
                      <th>Joined</th>
                      <th>Last login</th>
                      <th className="num">Conversations</th>
                      <th className="num">Book searches</th>
                      <th className="num">Cost</th>
                    </tr>
                  </thead>
                  <tbody>
                    {readers.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <button className="link py-1 text-left font-semibold" onClick={() => setOpen(r.id)}>
                            {r.name}
                          </button>
                          {r.disabled && <span className="ml-2 text-alert">Paused</span>}
                          <span className="block text-soft">{r.email}</span>
                        </td>
                        <td className="whitespace-nowrap">{formatDate(r.created_at)}</td>
                        <td className="whitespace-nowrap">{r.last_seen_at ? when(r.last_seen_at) : "–"}</td>
                        <td className="num">{r.conversations}</td>
                        <td className="num">{r.searches}</td>
                        <td className="num">{usd(r.cost_usd)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        );
      }}
    </Loaded>
  );
}

function ReaderPage({
  reader,
  reload,
  onBack,
}: {
  reader: ReaderRow;
  reload: () => Promise<void>;
  onBack: () => void;
}) {
  const { run, busy, note } = useAction();
  const [temporary, setTemporary] = useState("");
  const path = `/experimenter/readers/${reader.id}`;
  return (
    <>
      <button className="link ui mb-5 min-h-11" onClick={onBack}>All readers</button>
      <Panel title={reader.name} intro={reader.email}>
        <div className="flex flex-wrap items-center gap-3">
          <button
            className="btn btn-line"
            disabled={busy}
            onClick={() => {
              if (!confirm(`Give ${reader.name} a temporary password? Their current one stops working.`)) return;
              void run(async () => {
                const r = await api<{ temporary_password: string }>(`${path}/reset-password`, "POST");
                setTemporary(r.temporary_password);
              }, "Password reset");
            }}
          >
            Reset password
          </button>
          <button
            className="btn btn-line"
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api(path, "PATCH", { disabled: !reader.disabled });
                await reload();
              }, reader.disabled ? "Account restored" : "Account paused")
            }
          >
            {reader.disabled ? "Let them back in" : "Pause account"}
          </button>
          {note}
        </div>
        {temporary && (
          <p className="ui mt-4">
            Temporary password: <code className="rounded-[3px] bg-pencil-wash px-2 py-1 text-base">{temporary}</code>
            <span className="hint mt-1 block">Shown only once. They choose a new one when they log in.</span>
          </p>
        )}
      </Panel>
      <Loaded<ReaderConversation[]> path={`/readers/${reader.id}/conversations`}>
        {(talks) =>
          talks.length === 0 ? (
            <p className="ui border-t border-line py-6 text-soft">No conversations yet, or they were deleted.</p>
          ) : (
            talks.map((talk) => (
              <details key={talk.id} className="border-t border-line py-4">
                <summary>
                  <span className="font-display text-xl">{talk.title}</span>{" "}
                  <span className="ui text-soft">
                    {formatDate(talk.created_at)}
                    {talk.support_state !== "none" && <span className="text-alert"> · support was shown</span>}
                  </span>
                </summary>
                <p className="hint mt-3 max-w-[46rem]">
                  {[
                    talk.intake.life_stage,
                    ...talk.intake.happening,
                    ...talk.intake.feelings,
                    ...talk.intake.hopes,
                    talk.intake.book_kind,
                  ].join(" · ")}
                </p>
                {talk.intake.note && <p className="pencil mt-2 max-w-[46rem]">{talk.intake.note}</p>}
                <div className="mt-5 max-w-[46rem] space-y-3 text-base">
                  {talk.messages.map((m) => (
                    <p key={m.id} className={m.role === "user" ? "pencil pl-8" : ""}>{m.content}</p>
                  ))}
                </div>
                {talk.sets.map((set) => (
                  <section key={set.id} className="mt-6 max-w-[46rem]">
                    <h3 className="text-xl">Books, {when(set.created_at)}</h3>
                    {set.feedback && <p className="hint">Asked for: {set.feedback}</p>}
                    {set.error && <p className="ui text-alert">{set.error}</p>}
                    <ul className="ui mt-2">
                      {set.books.map((b, i) => (
                        <li key={i} className="flex justify-between gap-4 border-t border-line py-2">
                          <span className={b.swapped ? "text-soft line-through" : ""}>{b.title}, {b.author}</span>
                          <span className="tabular-nums">{b.match}%</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))}
              </details>
            ))
          )
        }
      </Loaded>
    </>
  );
}
