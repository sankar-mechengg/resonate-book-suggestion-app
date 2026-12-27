"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote } from "@/components/brand";
import { PasswordField } from "@/components/password-field";
import { api, errorText } from "@/lib/api";

export function LogInForm() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("/auth/login", "POST", {
        email: form.get("email"),
        password: form.get("password"),
      });
      router.push("/shelf");
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-8 space-y-5">
      <div>
        <label className="label" htmlFor="email">
          Email
        </label>
        <input id="email" name="email" type="email" className="field" autoComplete="email" required />
      </div>
      <PasswordField id="password" name="password" label="Password" autoComplete="current-password" />
      {error && <ErrorNote>{error}</ErrorNote>}
      <button className="btn btn-main w-full" disabled={busy}>
        {busy ? "Logging in…" : "Log in"}
      </button>
      <p className="hint">
        Forgot your password? Ask whoever invited you. They can give you a temporary one.
      </p>
    </form>
  );
}
