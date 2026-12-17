"use client";

import { useState } from "react";
import { api, type GuardInfo } from "@/lib/api";
import type { Lang } from "@/lib/contract";
import { useApi } from "@/lib/use-link";
import { LANGUAGES, words } from "@/lib/words";
import { CheckMessage } from "./CheckMessage";
import { Guard } from "./Guard";
import { Practice } from "./Practice";
import { Problem } from "./Shell";

const TABS = ["call", "message", "practice"] as const;

export function ParentScreen({ token, demo = false }: { token: string; demo?: boolean }) {
  const { data: info, error, reload } = useApi<GuardInfo>("/guard", token);
  const [tab, setTab] = useState<(typeof TABS)[number]>("call");
  const [chosen, setLang] = useState<Lang | null>(null);

  if (error) return <Problem>{error}</Problem>;
  if (!info) return <p className="text-quiet">Loading…</p>;
  const lang = chosen ?? info.parent.lang;
  const say = words(lang);

  /** Saved, so warnings on the next call are spoken in this language too. */
  async function change(next: Lang) {
    setLang(next);
    await api("/guard/language", token, { method: "PUT", body: { lang: next } }).catch(() => undefined);
    await reload();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" className="flex gap-1" lang={lang}>
          {TABS.map((name) => (
            <button
              key={name} role="tab" aria-selected={tab === name} onClick={() => setTab(name)}
              className={`min-h-12 border-b-4 px-4 text-xl ${tab === name ? "border-board font-bold" : "border-transparent text-quiet hover:text-ink"}`}
            >
              {say[name]}
            </button>
          ))}
        </div>
        <label>
          <span className="sr-only">Language</span>
          <select className="field w-auto" value={lang} onChange={(event) => void change(event.target.value as Lang)}>
            {Object.entries(LANGUAGES).map(([code, name]) => <option key={code} value={code} lang={code}>{name}</option>)}
          </select>
        </label>
      </div>
      <div role="tabpanel">
        {/* Stays mounted, so looking at another tab doesn't stop listening. */}
        <div hidden={tab !== "call"}><Guard token={token} info={info} lang={lang} samplesFirst={demo} /></div>
        {tab === "message" && <CheckMessage token={token} info={info} lang={lang} />}
        {tab === "practice" && <Practice token={token} info={info} lang={lang} onChange={() => void reload()} />}
      </div>
    </div>
  );
}
