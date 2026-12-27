"use client";

import { useState } from "react";
import { PasswordField } from "@/components/password-field";
import { api } from "@/lib/api";
import { TestButton } from "./models";
import { Panel, useAction } from "./shared";
import { providerName, type KeyStatus, type ProviderId, type Settings } from "./types";

const SOURCE = {
  console: "Set here",
  environment: "From the environment",
  unreadable: "Saved here, but APP_SECRET has changed. Enter it again.",
  none: "Not set",
};

export function Keys({ settings, reload }: { settings: Settings; reload: () => Promise<void> }) {
  const signup = settings.keys.find((k) => k.name === "signup")!;
  const providers = settings.keys.filter((k) => k.name !== "signup");
  return (
    <>
      {!settings.can_save_keys && (
        <p role="alert" className="ui mb-6 text-alert">
          Set APP_SECRET in the backend environment to be able to save keys here.
        </p>
      )}
      <Panel
        title="Sign-up secret key"
        intro="New readers need this key once, to create an account. Changing it does not affect people who already have one. A key set here replaces SIGNUP_SECRET_KEY from the environment."
      >
        <KeyRow status={signup} label="Secret key" canSave={settings.can_save_keys} reload={reload} />
      </Panel>
      <Panel
        title="AI provider keys"
        intro="A key set here replaces the one from the environment and is stored encrypted. Saved keys are never shown again, only their last four characters."
      >
        <div className="space-y-8">
          {providers.map((k) => (
            <KeyRow
              key={k.name}
              status={k}
              label={providerName(k.name)}
              canSave={settings.can_save_keys}
              reload={reload}
              test={{ provider: k.name as ProviderId, model: testModel(settings, k.name as ProviderId) }}
            />
          ))}
        </div>
      </Panel>
    </>
  );
}

function testModel(settings: Settings, provider: ProviderId) {
  const used = [...settings.ai.chat, ...settings.ai.search].find((c) => c.provider === provider);
  return used?.model ?? settings.suggested_models[provider][0];
}

function KeyRow({
  status,
  label,
  canSave,
  reload,
  test,
}: {
  status: KeyStatus;
  label: string;
  canSave: boolean;
  reload: () => Promise<void>;
  test?: { provider: ProviderId; model: string };
}) {
  const [value, setValue] = useState("");
  const { run, busy, note } = useAction();
  const path = `/experimenter/keys/${status.name}`;
  const saved = status.source === "console" || status.source === "unreadable";

  return (
    <form
      className="max-w-[40rem]"
      onSubmit={(e) => {
        e.preventDefault();
        void run(async () => {
          await api(path, "PUT", { value });
          setValue("");
          await reload();
        });
      }}
    >
      <PasswordField
        id={`key-${status.name}`}
        label={label}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder={status.source === "none" ? "Paste a key" : "Paste a new key to replace it"}
        autoComplete="off"
        spellCheck={false}
        hint={`${SOURCE[status.source]}${status.hint ? ` (${status.hint})` : ""}`}
      />
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <button className="btn btn-main btn-small min-h-11" disabled={busy || !canSave || value.trim().length < 6}>
          Save key
        </button>
        {saved && (
          <button
            type="button"
            className="btn btn-line btn-small min-h-11"
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api(path, "DELETE");
                await reload();
              }, "Removed")
            }
          >
            {status.in_environment ? "Go back to the environment key" : "Remove"}
          </button>
        )}
        {test && status.source !== "none" && <TestButton choice={test} />}
        {note}
      </div>
    </form>
  );
}
