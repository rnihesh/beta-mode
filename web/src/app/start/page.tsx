"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Problem, Shell } from "@/components/Shell";
import { CodeStep } from "@/components/SignIn";
import { ApiError, api } from "@/lib/api";
import { saveSession } from "@/lib/session";
import { LANGUAGES } from "@/lib/words";

export default function Page() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);

  async function create(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      await api("/families", "", { body: Object.fromEntries(form) });
      setEmail(String(form.get("email")).trim().toLowerCase());
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
    setBusy(false);
  }

  return (
    <Shell>
      <h1 className="pt-4 font-sign text-4xl">Set up your family</h1>
      <p className="mt-2 max-w-[60ch] text-quiet">
        No password. You sign in with a code sent to your email, and alerts reach you there too.
      </p>
      <div className="mt-7">
        {email ? (
          <CodeStep email={email} onBack={() => setEmail(null)} onDone={(token) => { saveSession(token); router.push("/family"); }} />
        ) : (
          <form className="grid max-w-md gap-4" onSubmit={(event) => { event.preventDefault(); void create(new FormData(event.currentTarget)); }}>
            <label>Your name <input name="guardian_name" required maxLength={60} autoComplete="given-name" className="field" /></label>
            <label>Your email <input name="email" type="email" required maxLength={200} autoComplete="email" className="field" /></label>
            <label>What do you call your parent? <input name="parent_name" required maxLength={60} placeholder="Papa, Mummy, Dadi" className="field" /></label>
            <label>Their phone number, so you can call them from an alert <input name="parent_phone" type="tel" maxLength={20} className="field" /></label>
            <label>Language for warnings
              <select name="parent_lang" className="field">{Object.entries(LANGUAGES).map(([code, name]) => <option key={code} value={code} lang={code}>{name}</option>)}</select>
            </label>
            <button className="btn btn-main min-h-12" disabled={busy}>{busy ? "Sending code…" : "Email me a code"}</button>
            <p className="text-quiet">Already set up? <a className="link" href="/family">Sign in</a>.</p>
            {error && <Problem>{error}</Problem>}
          </form>
        )}
      </div>
    </Shell>
  );
}
