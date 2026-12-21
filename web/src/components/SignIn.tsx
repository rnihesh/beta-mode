"use client";

import { useState } from "react";
import { ApiError, api, type SignedIn } from "@/lib/api";
import { Problem } from "./Shell";

/** Step two of signing in or setting up: the 6-digit code from the email. */
export function CodeStep({ email, onDone, onBack }: { email: string; onDone: (token: string) => void; onBack: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  async function check(code: string) {
    setBusy(true);
    setError(null);
    try {
      const done = await api<SignedIn>("/login/verify", "", { body: { email, code } });
      onDone(done.token);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
      setBusy(false);
    }
  }

  async function resend() {
    setError(null);
    try {
      await api("/login", "", { body: { email } });
      setNote("If the email has a family, a new code is on its way.");
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
  }

  return (
    <form className="grid max-w-md gap-4" onSubmit={(event) => { event.preventDefault(); void check(String(new FormData(event.currentTarget).get("code") ?? "")); }}>
      <p>We sent a 6-digit code to <strong>{email}</strong>. It works for 10 minutes.</p>
      <label>Code
        <input name="code" required inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" title="The 6 digits from the email" maxLength={6} autoFocus onInput={(event) => { event.currentTarget.value = event.currentTarget.value.replace(/\D/g, ""); }} className="field text-2xl tracking-[0.4em]" />
      </label>
      <button className="btn btn-main min-h-12" disabled={busy}>{busy ? "Checking…" : "Continue"}</button>
      <p className="flex gap-4 text-quiet">
        <button type="button" className="link" onClick={() => void resend()}>Send a new code</button>
        <button type="button" className="link" onClick={onBack}>Use another email</button>
      </p>
      {note && <p role="status">{note}</p>}
      {error && <Problem>{error}</Problem>}
    </form>
  );
}

export function SignIn({ onDone }: { onDone: (token: string) => void }) {
  const [email, setEmail] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function ask(address: string) {
    setBusy(true);
    setError(null);
    try {
      await api("/login", "", { body: { email: address } });
      setEmail(address.trim().toLowerCase());
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
    setBusy(false);
  }

  return (
    <div className="pt-4">
      <h1 className="font-sign text-4xl">Sign in to your family page</h1>
      <div className="mt-7">
        {email ? (
          <CodeStep email={email} onDone={onDone} onBack={() => setEmail(null)} />
        ) : (
          <form className="grid max-w-md gap-4" onSubmit={(event) => { event.preventDefault(); void ask(String(new FormData(event.currentTarget).get("email") ?? "")); }}>
            <label>Your email <input name="email" type="email" required autoComplete="email" maxLength={200} className="field" /></label>
            <button className="btn btn-main min-h-12" disabled={busy}>{busy ? "Sending…" : "Email me a code"}</button>
            <p className="text-quiet">New here? <a className="link" href="/start">Set up your family</a>.</p>
            {error && <Problem>{error}</Problem>}
          </form>
        )}
      </div>
    </div>
  );
}
