"use client";

import { useState } from "react";
import { ApiError, api, type CheckReply, type GuardInfo } from "@/lib/api";
import type { Lang } from "@/lib/contract";
import { fill, words } from "@/lib/words";
import { Evidence } from "./Evidence";
import { Problem } from "./Shell";

export function CheckMessage({ token, info, lang }: { token: string; info: GuardInfo; lang: Lang }) {
  const say = words(lang);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<CheckReply | null>(null);
  const [error, setError] = useState<string | null>(null);
  const filesReady = info.screenshots_ready || info.live_ready;

  async function send(path: string, options: { body?: unknown; file?: File }) {
    setBusy(true);
    setError(null);
    setReply(null);
    try {
      setReply(await api<CheckReply>(path, token, options));
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : say.lost);
    } finally {
      setBusy(false);
    }
  }

  const level = reply?.check.verdict.level;
  return (
    <div className="space-y-5" lang={lang}>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          void send("/checks", { body: { text } });
        }}
      >
        <label className="block text-xl font-bold" htmlFor="message">{say.messageHelp}</label>
        <textarea id="message" className="field min-h-36 text-lg" maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="flex flex-wrap gap-3">
          <button className="btn btn-main min-h-14 px-7 text-xl" disabled={busy || !text.trim()}>{busy ? say.checking : say.check}</button>
          {filesReady && (
            <label className="btn btn-plain min-h-14 focus-within:outline-3 focus-within:outline-blue">
              {say.picture}
              <input
                type="file" className="sr-only" disabled={busy}
                accept={[info.screenshots_ready && "image/png,image/jpeg,image/webp", info.live_ready && "audio/*"].filter(Boolean).join(",")}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  event.target.value = "";
                  if (file) void send("/checks/file", { file });
                }}
              />
            </label>
          )}
        </div>
      </form>

      {error && <Problem>{error}</Problem>}
      {reply && (
        <section aria-live="polite" className="space-y-5">
          <div className={`space-y-2 p-7 ${level === "danger" ? "board board-danger" : level === "watch" ? "board" : "rounded-[10px] bg-green text-page"}`}>
            <p className="font-sign text-3xl leading-snug">
              {level === "safe" ? say.safe : level === "watch" ? say.watch : reply.warning?.text}
            </p>
            {level === "safe" && <p className="text-lg">{say.safeHelp}</p>}
            {reply.told && <p className="text-xl font-bold">{reply.told.delivered ? fill(say.told, reply.told.name) : fill(say.telling, reply.told.name)}</p>}
          </div>
          {level !== "safe" && <div lang="en"><Evidence verdict={reply.check.verdict} /></div>}
        </section>
      )}
    </div>
  );
}
