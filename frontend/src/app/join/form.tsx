"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote } from "@/components/brand";
import { PasswordField } from "@/components/password-field";
import { api, errorText } from "@/lib/api";

export function JoinForm() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("/auth/signup", "POST", {
        name: form.get("name"),
        email: form.get("email"),
        password: form.get("password"),
        secret_key: form.get("secret_key"),
        consent: form.get("consent") === "on",
      });
      router.push("/begin");
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-8 space-y-5">
      <div>
        <label className="label" htmlFor="name">
          What should we call you?
        </label>
        <input id="name" name="name" className="field" autoComplete="given-name" maxLength={60} required />
      </div>
      <div>
        <label className="label" htmlFor="email">
          Email
        </label>
        <input id="email" name="email" type="email" className="field" autoComplete="email" required />
      </div>
      <PasswordField
        id="password"
        name="password"
        label="Password"
        hint="At least 8 characters."
        autoComplete="new-password"
        minLength={8}
      />
      <PasswordField
        id="secret_key"
        name="secret_key"
        label="Secret key"
        hint="From whoever invited you. You only need it once."
        autoComplete="off"
      />
      <label className="ui flex cursor-pointer gap-3 border-t border-line pt-5">
        <input type="checkbox" name="consent" required className="mt-0.5 size-5 shrink-0 accent-pencil" />
        <span>
          I understand that the person who runs this site can read my conversations, and that what I
          write is sent to an AI provider. I can delete it at any time.
        </span>
      </label>
      {error && <ErrorNote>{error}</ErrorNote>}
      <button className="btn btn-main w-full" disabled={busy}>
        {busy ? "Creating your account…" : "Create account"}
      </button>
    </form>
  );
}
