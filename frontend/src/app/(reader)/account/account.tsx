"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNote } from "@/components/brand";
import { PasswordField } from "@/components/password-field";
import { useMe } from "@/components/reader-shell";
import { api, errorText } from "@/lib/api";

export function Account() {
  const { me, reloadMe } = useMe();
  const router = useRouter();
  const [saved, setSaved] = useState(false);
  const [passwordError, setPasswordError] = useState("");
  const [deleteError, setDeleteError] = useState("");

  async function changePassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setSaved(false);
    setPasswordError("");
    try {
      await api("/auth/password", "POST", {
        current_password: values.get("current"),
        new_password: values.get("new"),
      });
      form.reset();
      setSaved(true);
      await reloadMe();
    } catch (reason) {
      setPasswordError(errorText(reason));
    }
  }

  async function logOut() {
    await api("/auth/logout", "POST").catch(() => undefined);
    router.push("/");
  }

  async function deleteAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = new FormData(event.currentTarget).get("password");
    setDeleteError("");
    try {
      await api("/auth/delete-account", "POST", { password });
      router.push("/");
    } catch (reason) {
      setDeleteError(errorText(reason));
    }
  }

  return (
    <main className="wrap max-w-[44rem] grow py-10 sm:py-14">
      <h1 className="text-[clamp(2.5rem,6vw,3.5rem)]">
        {me.must_change_password ? "Choose a new password" : me.name}
      </h1>
      <p className="mt-2 text-soft">
        {me.must_change_password
          ? "You logged in with a temporary password. Replace it to carry on."
          : me.email}
      </p>

      {!me.must_change_password && (
        <section className="mt-10 border-t border-ink pt-6">
          <h2 className="text-2xl">Left for today</h2>
          <dl className="mt-4 grid grid-cols-3 gap-4">
            {(
              [
                ["messages", me.remaining.messages],
                ["book searches", me.remaining.searches],
                ["swaps", me.remaining.swaps],
              ] as const
            ).map(([label, value]) => (
              <div key={label} className="flex flex-col-reverse">
                <dt className="ui text-soft">{label}</dt>
                <dd className="font-display text-4xl leading-tight">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <section className="mt-10 border-t border-ink pt-6">
        {!me.must_change_password && <h2 className="text-2xl">Change password</h2>}
        <form onSubmit={changePassword} className="mt-5 max-w-md space-y-5">
          <PasswordField
            id="current"
            name="current"
            label={me.must_change_password ? "Temporary password" : "Current password"}
            autoComplete="current-password"
          />
          <PasswordField
            id="new"
            name="new"
            label="New password"
            hint="At least 8 characters."
            autoComplete="new-password"
            minLength={8}
          />
          {passwordError && <ErrorNote>{passwordError}</ErrorNote>}
          <div className="flex items-center gap-4">
            <button className="btn btn-main">Save password</button>
            {saved && <span role="status" className="ui text-good">Password changed</span>}
          </div>
        </form>
      </section>

      <section className="mt-10 border-t border-ink pt-6">
        <h2 className="text-2xl">Log out</h2>
        <button className="btn btn-line mt-4" onClick={logOut}>Log out on this device</button>
      </section>

      {!me.must_change_password && (
        <section className="mt-10 border-t border-ink pt-6">
          <h2 className="text-2xl">Delete account</h2>
          <p className="mt-2 text-soft">
            Deletes your conversations, books, reading list and shared links for good.
          </p>
          <form onSubmit={deleteAccount} className="mt-5 max-w-md space-y-5">
            <PasswordField id="delete-password" name="password" label="Your password" autoComplete="current-password" />
            {deleteError && <ErrorNote>{deleteError}</ErrorNote>}
            <button className="btn border-alert text-alert hover:bg-alert hover:text-paper">
              Delete my account
            </button>
          </form>
        </section>
      )}
    </main>
  );
}
