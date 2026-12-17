"use client";

import type { GuardInfo } from "@/lib/api";
import type { Lang } from "@/lib/contract";
import { useGuard } from "@/lib/use-guard";
import { fill, words } from "@/lib/words";
import { Conversation } from "./Conversation";
import { Problem } from "./Shell";

export function Guard({ token, info, lang, samplesFirst = false }: {
  token: string; info: GuardInfo; lang: Lang; samplesFirst?: boolean;
}) {
  const { state, level, start, stop, reset } = useGuard(token, lang);
  const say = words(lang);
  const { status, warning, verdict, told } = state;
  const busy = status === "connecting" || status === "listening";
  const flags = verdict?.level === "safe" ? [] : (verdict?.flags ?? []);

  return (
    <div className="space-y-5" lang={lang}>
      <section
        aria-live="assertive"
        className={`flex min-h-72 flex-col justify-between gap-6 p-8 sm:p-10 ${warning ? "board board-danger alarm" : "board"}`}
      >
        {warning ? (
          <div className="space-y-3">
            <p lang={warning.lang} className="font-sign text-[clamp(1.75rem,5vw,2.75rem)] leading-snug">{warning.text}</p>
            {warning.lang !== "en" && <p lang="en" className="text-lg">{warning.text_en}</p>}
          </div>
        ) : (
          <div className="space-y-2">
            <p className="font-sign text-[clamp(2rem,6vw,3.25rem)] leading-tight">
              {busy ? (status === "connecting" ? say.connecting : say.listening) : say.ready}
            </p>
            <p className="max-w-[34ch] text-xl">{verdict?.level === "watch" ? <strong>{say.watch}</strong> : busy ? say.listeningHelp : say.listenHelp}</p>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4">
          {told && (
            <p className="text-xl font-bold">
              {told.delivered ? fill(say.told, told.name) : fill(say.telling, told.name)}
            </p>
          )}
          {busy ? (
            <button className={`btn min-h-14 px-6 text-xl ${warning ? "bg-white text-black" : "bg-black text-white"}`} onClick={stop}>
              {say.stop}
            </button>
          ) : status === "ended" && (warning || state.segments.length > 0) ? (
            <button className={`btn min-h-14 px-6 text-xl ${warning ? "bg-white text-black" : "bg-black text-white"}`} onClick={reset}>
              {say.again}
            </button>
          ) : (
            info.live_ready && (
              <button className="btn min-h-16 bg-black px-8 text-2xl text-white" onClick={() => void start()}>
                {say.listen}
              </button>
            )
          )}
          {status === "listening" && level > 0 && (
            <span aria-hidden className="h-2 w-32 overflow-hidden rounded bg-black/20">
              <span className="block h-full bg-black" style={{ width: `${Math.min(100, level * 160)}%` }} />
            </span>
          )}
        </div>
      </section>

      {state.error && <Problem>{state.error}</Problem>}

      {state.segments.length > 0 && (
        <Conversation live={busy} lines={state.segments} flags={flags} caller={say.caller} parent={info.parent.name} />
      )}

      {!busy && (samplesFirst || !info.live_ready) && (
        <section lang="en" className="space-y-3">
          <h2 className="text-xl font-bold">Play a sample call</h2>
          <p className="text-quiet">Written by us and read by a computer voice. Turn your sound on.</p>
          <ul className="flex flex-wrap gap-3">
            {info.samples.map((sample) => (
              <li key={sample.id}>
                <button className="btn btn-plain" onClick={() => void start(sample.id)}>{sample.title}</button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
