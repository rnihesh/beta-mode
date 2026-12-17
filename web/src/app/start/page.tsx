"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Problem, Shell } from "@/components/Shell";
import { ApiError, api, type NewFamily } from "@/lib/api";
import { LANGUAGES } from "@/lib/words";

export default function Page() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      const made = await api<NewFamily>("/families", "", { body: Object.fromEntries(form) });
      router.push(`/family#k=${made.token}`);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
      setBusy(false);
    }
  }

  return (
    <Shell>
      <h1 className="pt-4 font-sign text-4xl">Set up your family</h1>
      <p className="mt-2 max-w-[60ch] text-quiet">
        There's no password. You get a private link to your family page, so bookmark it. Anyone with the link can see the page.
      </p>
      <form className="mt-7 grid max-w-md gap-4" onSubmit={(event) => { event.preventDefault(); void create(new FormData(event.currentTarget)); }}>
        <label>Your name <input name="guardian_name" required maxLength={60} autoComplete="given-name" className="field" /></label>
        <label>What do you call your parent? <input name="parent_name" required maxLength={60} placeholder="Papa, Mummy, Dadi" className="field" /></label>
        <label>Their phone number, so you can call them from an alert <input name="parent_phone" type="tel" maxLength={20} className="field" /></label>
        <label>Language for warnings
          <select name="parent_lang" className="field">{Object.entries(LANGUAGES).map(([code, name]) => <option key={code} value={code} lang={code}>{name}</option>)}</select>
        </label>
        <button className="btn btn-main min-h-12" disabled={busy}>{busy ? "Setting up…" : "Create family page"}</button>
        {error && <Problem>{error}</Problem>}
      </form>
    </Shell>
  );
}
