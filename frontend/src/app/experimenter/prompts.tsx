"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { Loaded, Panel, useAction } from "./shared";
import { when, type Prompt } from "./types";

const ABOUT: Record<string, [string, string]> = {
  conversation: ["Conversation", "How the guide talks with readers, and when it decides it knows enough."],
  research: ["Web research", "How candidate books are looked for on the web."],
  matching: ["Matching", "How the final books are chosen and written about."],
};

export function Prompts() {
  return (
    <Loaded<Prompt[]> path="/prompts">
      {(prompts, reload) =>
        prompts.map((prompt) => (
          // A new key resets the editor whenever the active text changes.
          <Editor key={prompt.name + prompt.body} prompt={prompt} reload={reload} />
        ))
      }
    </Loaded>
  );
}

function Editor({ prompt, reload }: { prompt: Prompt; reload: () => Promise<void> }) {
  const [body, setBody] = useState(prompt.body);
  const { run, busy, note } = useAction();
  const [title, intro] = ABOUT[prompt.name];
  const path = `/experimenter/prompts/${prompt.name}`;
  const isDefault = !prompt.versions.some((v) => v.active);
  const changed = body.trim() !== prompt.body.trim();
  const act = (sub: string, data?: unknown) =>
    run(async () => {
      await api(path + sub, "POST", data);
      await reload();
    });

  return (
    <Panel title={title} intro={intro}>
      <label className="sr-only" htmlFor={`prompt-${prompt.name}`}>{title} prompt</label>
      <textarea
        id={`prompt-${prompt.name}`}
        className="field h-80 text-[0.9375rem] leading-relaxed"
        value={body}
        maxLength={20000}
        onChange={(e) => setBody(e.target.value)}
      />
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button className="btn btn-main" disabled={!changed || busy || body.trim().length < 20} onClick={() => act("", { body })}>
          Save as new version
        </button>
        {changed && <button className="btn btn-line" onClick={() => setBody(prompt.body)}>Undo changes</button>}
        {!isDefault && (
          <button className="btn btn-line" disabled={busy} onClick={() => act("/reset")}>Use the original</button>
        )}
        <span className="hint">{isDefault ? "Using the original prompt." : "Using a custom version."}</span>
        {note}
      </div>
      <details className="ui mt-4">
        <summary className="link w-fit py-1.5">Safety rules that are always added</summary>
        <pre className="hint mt-2 max-w-[60rem] whitespace-pre-wrap">{prompt.fixed_rules}</pre>
      </details>
      {prompt.versions.length > 0 && (
        <details className="ui">
          <summary className="link w-fit py-1.5">Earlier versions ({prompt.versions.length})</summary>
          <ul className="mt-2 border-t border-line">
            {prompt.versions.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-line py-2">
                <span className="w-28 shrink-0 text-soft">{when(v.created_at)}</span>
                <span className="min-w-0 flex-[1_1_14rem] truncate">{v.body}</span>
                {v.active ? (
                  <span className="py-2.5">In use</span>
                ) : (
                  <button className="link min-h-11" disabled={busy} onClick={() => act(`/versions/${v.id}/activate`)}>
                    Use this one
                  </button>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </Panel>
  );
}
