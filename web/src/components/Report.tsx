"use client";

import { useState } from "react";
import { ApiError, api, type Medium, type ReportDraft } from "@/lib/api";
import type { Complaint } from "@/lib/contract";
import { when } from "@/lib/words";
import { Problem } from "./Shell";

const PORTAL: Record<Complaint["portal"], string> = {
  chakshu: "Chakshu, Sanchar Saathi", ncrp: "cybercrime.gov.in", "1909": "1909 by SMS",
};

function Copy({ label, value }: { label: string; value: string }) {
  const [done, setDone] = useState(false);
  if (!value) return null;
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <div className="min-w-0"><dt className="text-quiet">{label}</dt><dd className="break-words">{value}</dd></div>
      <button
        className="link shrink-0"
        onClick={() => void navigator.clipboard.writeText(value).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); })}
      >
        {done ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

export function Report({ itemId, isCall, parentName, token, filed, onChange }: {
  itemId: string; isCall: boolean; parentName: string; token: string; filed: Complaint[]; onChange: () => void;
}) {
  const [medium, setMedium] = useState<Medium>(isCall ? "Call" : "SMS");
  const [sender, setSender] = useState("");
  const [draft, setDraft] = useState<ReportDraft | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "That didn't work. Try again.");
    }
  }

  return (
    <section className="space-y-4 rounded-md bg-soft p-5">
      <h3 className="text-lg font-bold">Report this to the government</h3>
      {filed.map((c) => (
        <p key={c.id}>Filed with {PORTAL[c.portal]} on {when(c.filed_at)}{c.reference && <>, reference <strong>{c.reference}</strong></>}.</p>
      ))}
      <p>
        <strong>If money is gone,</strong> call <a className="link font-bold" href="tel:1930">1930</a> first. The sooner you call, the better the chance of stopping the payment. Then file at{" "}
        <a className="link" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">cybercrime.gov.in</a>.
      </p>
      {!draft ? (
        <form className="grid gap-3" onSubmit={(event) => { event.preventDefault(); void run(async () => setDraft(await api<ReportDraft>(`/family/items/${itemId}/report`, token, { body: { sender, medium } }))); }}>
          <label>{isCall ? "Number that called" : "Number or name it came from"}
            <input className="field" required maxLength={40} value={sender} onChange={(e) => setSender(e.target.value)} />
          </label>
          <label>It came by
            <select className="field" value={medium} onChange={(e) => setMedium(e.target.value as Medium)}>
              <option value="Call">Phone call</option><option value="SMS">SMS</option><option value="WhatsApp">WhatsApp</option>
            </select>
          </label>
          <button className="btn btn-main">Prepare my report</button>
        </form>
      ) : (
        <>
          {draft.too_old && <Problem>Chakshu only takes reports from the last 30 days. This one is older.</Problem>}
          <p>
            Copy these into the form. Chakshu will send an OTP to {parentName}'s phone and ask you to confirm it's true, so only you can press submit.
            {draft.needs_screenshot && " Keep a screenshot of the message ready."}
          </p>
          <dl className="divide-y divide-line">
            <Copy label="Medium" value={draft.medium} />
            <Copy label="Category" value={draft.category} />
            <Copy label="Number it came from" value={draft.sender} />
            <Copy label="Date" value={draft.happened_on} />
            <Copy label="Time" value={draft.happened_at} />
            <Copy label="Complaint details" value={draft.details} />
            <Copy label="Phone numbers in the message" value={draft.phone_numbers.join(", ")} />
            <Copy label="Links in the message" value={draft.links.join(", ")} />
          </dl>
          <div className="flex flex-wrap gap-3">
            <a className="btn btn-main" href={draft.chakshu_url} target="_blank" rel="noreferrer">Open the Chakshu form</a>
            {draft.sms_1909 && <a className="btn btn-plain" href={draft.sms_1909}>Text 1909 instead</a>}
          </div>
          {draft.sms_1909 && <p className="text-quiet">Text 1909 from {parentName}'s own phone. It's for unwanted calls and SMS.</p>}
          <form
            className="grid gap-3 border-t border-line pt-4"
            onSubmit={(event) => {
              event.preventDefault();
              const body = Object.fromEntries(new FormData(event.currentTarget));
              void run(async () => { await api(`/family/items/${itemId}/filed`, token, { body }); setDraft(null); onChange(); });
            }}
          >
            <p className="font-bold">Filed it? Save the reference number here.</p>
            <label>Where <select name="portal" className="field">{(["chakshu", "ncrp", "1909"] as const).map((id) => <option key={id} value={id}>{PORTAL[id]}</option>)}</select></label>
            <label>Reference number <input name="reference" maxLength={60} className="field" /></label>
            <button className="btn btn-plain">Save</button>
          </form>
        </>
      )}
      {error && <Problem>{error}</Problem>}
    </section>
  );
}
