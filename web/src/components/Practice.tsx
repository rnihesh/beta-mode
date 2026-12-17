"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, api, type DrillTurn, type GuardInfo, type Script } from "@/lib/api";
import type { Lang } from "@/lib/contract";
import { hush, speak } from "@/lib/speak";
import { useApi } from "@/lib/use-link";
import { CUE, fill, words } from "@/lib/words";
import { Problem } from "./Shell";

export function Practice({ token, info, lang, onChange }: {
  token: string; info: GuardInfo; lang: Lang; onChange: () => void;
}) {
  const say = words(lang);
  const scripts = useApi<Script[]>("/drills/scripts", "");
  const [turn, setTurn] = useState<DrillTurn | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => hush, []);

  async function go(path: string, body: unknown, method = "POST") {
    setBusy(true);
    setError(null);
    hush();
    try {
      const reply = await api<{ turn?: DrillTurn }>(path, token, { method, body });
      if (!reply.turn) return onChange();
      setTurn(reply.turn);
      setAnswer("");
      const { done, report } = reply.turn;
      void speak(done ? report.tip : reply.turn.say, reply.turn.lang, reply.turn.audio);
      if (!done) input.current?.focus();
      else onChange();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : say.lost);
    } finally {
      setBusy(false);
    }
  }

  if (turn && !turn.done) {
    return (
      <div className="space-y-5" lang={lang}>
        <section aria-live="polite" className="board min-h-56 space-y-3 p-8 sm:p-10">
          <p className="text-lg" lang="en">{turn.report.title}, practice call</p>
          <p lang={turn.lang} className="font-sign text-3xl leading-snug">{turn.say}</p>
          {turn.lang !== "en" && <p lang="en" className="text-lg">{turn.say_en}</p>}
        </section>
        <form
          className="flex flex-wrap gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            void go(`/drills/${turn.report.id}`, { text: answer });
          }}
        >
          <label className="sr-only" htmlFor="answer">{say.typeReply}</label>
          <input id="answer" ref={input} className="field min-w-56 flex-1 text-lg" autoComplete="off" maxLength={500} placeholder={say.typeReply} value={answer} onChange={(e) => setAnswer(e.target.value)} />
          <button className="btn btn-plain min-h-14 text-lg" disabled={busy || !answer.trim()}>{say.send}</button>
          <button type="button" className="btn min-h-14 bg-[#b80f1b] px-7 text-xl text-white" disabled={busy} onClick={() => void go(`/drills/${turn.report.id}`, { action: "hang_up" })}>
            {say.hangUp}
          </button>
        </form>
        {error && <Problem>{error}</Problem>}
      </div>
    );
  }

  return (
    <div className="space-y-6" lang={lang}>
      {turn?.done && (
        <section aria-live="polite" className={`space-y-3 p-8 ${turn.report.outcome === "slipped" ? "board board-danger" : "board"}`}>
          <p className="font-sign text-3xl">{turn.report.outcome === "slipped" ? say.drillLost : say.drillWon}</p>
          <p className="text-xl">{turn.report.tip}</p>
          {turn.report.missed[0] && <p lang="en">What to notice: {CUE[turn.report.missed[0]].toLowerCase()}.</p>}
        </section>
      )}
      <p className="text-xl">{say.practiceHelp}</p>
      {error && <Problem>{error}</Problem>}
      {info.parent.drill_consent ? (
        <>
          <ul className="divide-y divide-line border-y border-line">
            {scripts.data?.map((script) => {
              const asked = info.invites.some((invite) => invite.script_id === script.id);
              return (
                <li key={script.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                  <div lang="en">
                    <p className="text-lg font-bold">{script.title}</p>
                    <p className="text-quiet">{script.about}</p>
                    {asked && <p className="font-bold" lang={lang}>{fill(say.asked, info.guardian_name)}</p>}
                  </div>
                  <button className={`btn ${asked ? "btn-main" : "btn-plain"}`} disabled={busy} onClick={() => void go("/drills", { script_id: script.id })}>
                    {say.practice}
                  </button>
                </li>
              );
            })}
          </ul>
          <button className="link" onClick={() => void go("/guard/consent", { agreed: false }, "PUT")}>{say.disagree}</button>
        </>
      ) : (
        <button className="btn btn-main min-h-14 px-7 text-xl" disabled={busy} onClick={() => void go("/guard/consent", { agreed: true }, "PUT")}>{say.agree}</button>
      )}
    </div>
  );
}
