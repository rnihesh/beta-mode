"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { FamilyTimeline } from "@/components/FamilyTimeline";
import { ParentScreen } from "@/components/ParentScreen";
import { Problem, Shell } from "@/components/Shell";
import { ApiError, api, type FamilyPage, type NewFamily } from "@/lib/api";
import { useApi } from "@/lib/use-link";

type Keys = { child: string; parent: string };
const SAVED = "beta-mode-demo";

/** A throwaway family, kept for this browser tab so a reload doesn't lose it. */
async function demoKeys(): Promise<Keys> {
  const saved = sessionStorage.getItem(SAVED);
  if (saved) {
    const keys = JSON.parse(saved) as Keys;
    if (await api("/guard", keys.parent).then(() => true, () => false)) return keys;
  }
  const made = await api<NewFamily>("/families", "", {
    body: { guardian_name: "Asha", parent_name: "Papa", parent_lang: "hi" },
  });
  const keys = { child: made.token, parent: made.family.parents[0].guard_token };
  sessionStorage.setItem(SAVED, JSON.stringify(keys));
  return keys;
}

export default function Page() {
  const [keys, setKeys] = useState<Keys | null>(null);
  const [error, setError] = useState<string | null>(null);
  const asked = useRef(false);
  const family = useApi<FamilyPage>("/family", keys?.child ?? null, 1500);

  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    demoKeys().then(setKeys, (problem) =>
      setError(problem instanceof ApiError ? problem.message : "The demo didn't start. Reload the page."),
    );
  }, []);

  return (
    <Shell wide>
      <h1 className="pt-4 font-sign text-4xl">Both sides of one call</h1>
      <p className="mt-2 max-w-[65ch] text-quiet">
        Play the fake CBI call on Papa's screen and watch Asha's page. Nothing here is linked to you.{" "}
        <Link className="link" href="/start">Set up your own family</Link>
      </p>
      {error && <div className="mt-6"><Problem>{error}</Problem></div>}
      {keys && (
        <div className="mt-8 grid items-start gap-12 lg:grid-cols-[1.15fr_1fr]">
          <section aria-label="Papa's screen" className="space-y-3">
            <h2 className="text-lg font-bold">Papa's screen</h2>
            <ParentScreen token={keys.parent} demo />
          </section>
          <section aria-label="Asha's page" className="space-y-3 border-line lg:border-l lg:pl-12">
            <h2 className="text-lg font-bold">Asha's page</h2>
            {family.data && <FamilyTimeline page={family.data} token={keys.child} onChange={() => void family.reload()} />}
          </section>
        </div>
      )}
    </Shell>
  );
}
