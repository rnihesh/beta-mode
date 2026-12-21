"use client";

import { useState } from "react";
import { ApiError, api, type FamilyPage, type Script } from "@/lib/api";
import type { Parent } from "@/lib/contract";
import { useApi } from "@/lib/use-link";
import { LANGUAGES } from "@/lib/words";
import { Fold } from "./Fold";
import { Problem } from "./Shell";

function ParentRow({ parent, token, scripts, onChange }: { parent: Parent; token: string; scripts: Script[]; onChange: () => void }) {
  const [note, setNote] = useState<string | null>(null);

  async function share() {
    const url = `${location.origin}/guard#k=${parent.guard_token}`;
    if (navigator.share) return navigator.share({ title: "Beta Mode", url }).catch(() => undefined);
    await navigator.clipboard.writeText(url);
    setNote("Link copied. Open it on the device that will listen.");
  }

  async function invite(scriptId: string) {
    try {
      await api("/family/invites", token, { body: { script_id: scriptId, parent_id: parent.id } });
      setNote(`${parent.name} will see it under Practise.`);
      onChange();
    } catch (problem) {
      setNote(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
  }

  return (
    <li className="space-y-2 py-4">
      <p className="text-lg font-bold">{parent.name}</p>
      <div className="flex flex-wrap gap-2">
        <a className="btn btn-main" href={`/guard#k=${parent.guard_token}`} target="_blank" rel="noreferrer">Open listening screen</a>
        <button className="btn btn-plain" onClick={() => void share()}>Share link</button>
      </div>
      {parent.drill_consent ? (
        <label className="block">
          Ask {parent.name} to practise{" "}
          <select className="field mt-1" value="" onChange={(event) => void invite(event.target.value)}>
            <option value="" disabled>Choose a practice call</option>
            {scripts.map((script) => <option key={script.id} value={script.id}>{script.title}</option>)}
          </select>
        </label>
      ) : (
        <p className="text-quiet">Practice calls are off until {parent.name} turns them on.</p>
      )}
      {note && <p role="status">{note}</p>}
    </li>
  );
}

export function FamilySettings({ page, token, onChange }: { page: FamilyPage; token: string; onChange: () => void }) {
  const { family } = page.timeline;
  const scripts = useApi<Script[]>("/drills/scripts", "");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const linked = Boolean(family.guardian.telegram_chat_id);

  async function run(action: () => Promise<unknown>, done: string) {
    setStatus(null);
    setError(null);
    try {
      await action();
      setStatus(done);
      onChange();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
  }

  return (
    <div className="space-y-9">
      <section>
        <h2 className="text-xl font-bold">Parents</h2>
        <ul className="mt-1 divide-y divide-line border-y border-line">
          {family.parents.map((parent) => <ParentRow key={parent.id} parent={parent} token={token} scripts={scripts.data ?? []} onChange={onChange} />)}
        </ul>
        <Fold title="Add another parent">
          <form
            className="grid gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              const form = event.currentTarget;
              const body = Object.fromEntries(new FormData(form));
              void run(() => api("/family/parents", token, { body }), "Added.").then(() => form.reset());
            }}
          >
            <label>Name <input name="name" required maxLength={60} className="field" /></label>
            <label>Phone <input name="phone" type="tel" maxLength={20} className="field" /></label>
            <label>Language <select name="lang" className="field">{Object.entries(LANGUAGES).map(([code, name]) => <option key={code} value={code} lang={code}>{name}</option>)}</select></label>
            <button className="btn btn-plain">Add parent</button>
          </form>
        </Fold>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-bold">Where alerts go</h2>
        {linked ? <p className="flex items-center gap-2"><span aria-hidden className="size-3 rounded-full bg-green" />Telegram is connected</p> : page.telegram_link ? (
          <div className="space-y-2">
            <a className="btn btn-main" href={page.telegram_link} target="_blank" rel="noreferrer">Connect Telegram</a>
            <p>If the bot doesn't recognise you, send it this code: <code className="font-bold select-all">{family.link_code}</code></p>
          </div>
        ) : <p className="text-quiet">Telegram isn't set up on this server, so alerts only show on this page.</p>}
        <form
          className="grid gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            const body = Object.fromEntries(new FormData(event.currentTarget));
            void run(() => api("/family/contacts", token, { method: "PUT", body }), "Saved.");
          }}
        >
          {page.email_ready && <label>Your email <input name="email" type="email" defaultValue={family.guardian.email} className="field" /></label>}
          <label>Who should we tell if you don't answer in a minute?
            <input name="backup_name" maxLength={60} defaultValue={family.backup?.name} placeholder="Name" className="field" />
          </label>
          {page.email_ready && <label>Their email <input name="backup_email" type="email" defaultValue={family.backup?.email} className="field" /></label>}
          <button className="btn btn-plain">Save contacts</button>
        </form>
        {family.backup?.telegram_chat_id ? (
          <p className="flex items-center gap-2"><span aria-hidden className="size-3 rounded-full bg-green" />{family.backup.name} is connected on Telegram</p>
        ) : family.backup && page.backup_telegram_link && (
          <p>Send {family.backup.name} <a className="link" href={page.backup_telegram_link}>this Telegram link</a> so alerts can reach them. It works once.</p>
        )}
        {status && <p role="status">{status}</p>}
        {error && <Problem>{error}</Problem>}
      </section>

      <section>
        <button
          className="link text-red"
          onClick={() => {
            if (!confirm("Delete this family, its history and every link? This can't be undone.")) return;
            void run(async () => {
              await api("/family", token, { method: "DELETE" });
              location.assign("/");
            }, "Deleted.");
          }}
        >
          Delete everything
        </button>
      </section>
    </div>
  );
}
