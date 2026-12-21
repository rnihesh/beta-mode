"use client";

import { useState } from "react";
import { ApiError, api, type FamilyPage } from "@/lib/api";
import type { Alert, CallRecord, DrillReport, MessageCheck, Timeline } from "@/lib/contract";
import { CUE, KIND, OUTCOME, when } from "@/lib/words";
import { Conversation } from "./Conversation";
import { Evidence } from "./Evidence";
import { Fold } from "./Fold";
import { Report } from "./Report";

type Entry =
  | { kind: "call"; at: string; item: CallRecord }
  | { kind: "check"; at: string; item: MessageCheck }
  | { kind: "drill"; at: string; item: DrillReport };

export function entries(timeline: Timeline): Entry[] {
  return [
    ...timeline.calls.map((item) => ({ kind: "call", at: item.started_at, item }) as const),
    ...timeline.checks.map((item) => ({ kind: "check", at: item.created_at, item }) as const),
    ...timeline.drills.map((item) => ({ kind: "drill", at: item.started_at, item }) as const),
  ].sort((a, b) => b.at.localeCompare(a.at));
}

const CHANNEL = { telegram: "Telegram", email: "email", dashboard: "this page" };

function OpenAlert({ alert, token, onChange }: { alert: Alert; token: string; onChange: () => void }) {
  const { verdict } = alert;
  const sent = alert.deliveries.filter((d) => d.state === "sent").map((d) => CHANNEL[d.channel]);
  const failed = alert.deliveries.filter((d) => d.state === "failed").map((d) => CHANNEL[d.channel]);
  return (
    <li className="board board-danger space-y-4 p-7">
      <div>
        <h3 className="font-sign text-3xl leading-snug">
          {alert.parent_name} {alert.source === "call" ? "may be talking to a scammer" : "got a scam message"}
        </h3>
        <p className="text-lg">{KIND[verdict.kind ?? "other"]}, {when(alert.created_at)}</p>
      </div>
      <ul className="space-y-1 text-lg">
        {[...new Set(verdict.flags.map((flag) => flag.quote))].slice(0, 3).map((quote) => <li key={quote}>“{quote}”</li>)}
      </ul>
      {verdict.advisory && (
        <p>
          {verdict.advisory.issuer}: {verdict.advisory.advice_en}{" "}
          <a className="underline underline-offset-3" href={verdict.advisory.url} target="_blank" rel="noreferrer">Read the advisory</a>
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        {alert.parent_phone && <a className="btn bg-white text-black" href={`tel:${alert.parent_phone.replace(/[^+\d]/g, "")}`}>Call {alert.parent_name}</a>}
        <button
          className="btn border-2 border-white"
          onClick={async () => {
            await api(`/alerts/${alert.id}/ack`, token, { method: "POST" }).catch(() => undefined);
            onChange();
          }}
        >
          I'm on it
        </button>
      </div>
      <p>
        Sent to {sent.join(" and ")}.{failed.length > 0 && ` Couldn't send by ${failed.join(" or ")}.`}
        {alert.state === "escalated" && " Nobody answered, so your backup was told too."}
      </p>
    </li>
  );
}

export function FamilyTimeline({ page, token, onChange }: { page: FamilyPage; token: string; onChange: () => void }) {
  const { timeline } = page;
  const [removing, setRemoving] = useState<string | null>(null);
  const [problem, setProblem] = useState<{ id: string; text: string } | null>(null);
  const open = timeline.alerts.filter((alert) => alert.state !== "acknowledged");
  const names = new Map(timeline.family.parents.map((p) => [p.id, p.name]));
  const list = entries(timeline);

  async function remove(id: string) {
    setRemoving(id);
    setProblem(null);
    try {
      await api(`/family/items/${id}`, token, { method: "DELETE" });
      onChange();
    } catch (error) {
      setProblem({ id, text: error instanceof ApiError ? error.message : "That wasn't deleted. Try again." });
    }
    setRemoving(null);
  }

  return (
    <div className="space-y-8">
      {open.length > 0 && (
        <div className="space-y-3">
          <ul aria-live="assertive"><OpenAlert key={open[0].id} alert={open[0]} token={token} onChange={onChange} /></ul>
          {open.length > 1 && (
            <Fold title={<strong>{open.length - 1} earlier {open.length === 2 ? "alert" : "alerts"} waiting for you</strong>}>
              <ul className="space-y-4">
                {open.slice(1).map((alert) => <OpenAlert key={alert.id} alert={alert} token={token} onChange={onChange} />)}
              </ul>
            </Fold>
          )}
        </div>
      )}
      <section>
        <h2 className="text-xl font-bold">Calls, messages and practice</h2>
        {list.length === 0 ? (
          <p className="mt-2 text-quiet">Nothing yet. Calls and messages show up here as soon as they're checked.</p>
        ) : (
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {list.map(({ kind, item, at }) => {
              const who = names.get(item.parent_id) ?? "Parent";
              const level = kind === "drill" ? (item.outcome === "slipped" ? "danger" : "safe") : (item.verdict?.level ?? "safe");
              const result = kind === "drill" ? OUTCOME[item.outcome] : level === "safe" ? "Looks ordinary" : KIND[item.verdict?.kind ?? "other"];
              return (
                <li key={item.id}>
                  <Fold
                    title={
                      <span className="flex items-center gap-3">
                        <span aria-hidden className={`size-3 shrink-0 rounded-full ${level === "danger" ? "bg-red" : level === "watch" ? "bg-board" : "bg-green"}`} />
                        <span className="min-w-0">
                          <span className="block font-bold">{result}</span>
                          <span className="block text-quiet">
                            {kind === "call" ? `${who}'s ${item.sample ? "sample " : ""}call` : kind === "check" ? `${who}'s message` : `${who}'s practice call`}, <time dateTime={at}>{when(at)}</time>
                          </span>
                        </span>
                      </span>
                    }
                  >
                    <div className="space-y-5">
                      {kind === "call" && (
                        <Conversation lines={item.transcript} flags={level === "safe" ? [] : (item.verdict?.flags ?? [])} caller="Caller" parent={who} />
                      )}
                      {kind === "check" && <p className="bubble bubble-caller whitespace-pre-wrap">{item.text}</p>}
                      {kind === "drill" ? <ReportCard report={item} /> : item.verdict && <Evidence verdict={item.verdict} />}
                      {kind !== "drill" && level !== "safe" && !(kind === "call" && item.sample) && (
                        <Report itemId={item.id} isCall={kind === "call"} parentName={who} token={token} onChange={onChange} filed={timeline.complaints.filter((c) => c.item_id === item.id)} />
                      )}
                      <button className="link" disabled={removing === item.id} onClick={() => void remove(item.id)}>Delete this</button>
                      {problem?.id === item.id && <p role="alert" className="text-red">{problem.text}</p>}
                    </div>
                  </Fold>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

function ReportCard({ report }: { report: DrillReport }) {
  return (
    <div className="space-y-3">
      <p>{report.title}. Got through {report.steps.length} {report.steps.length === 1 ? "line" : "lines"} of the script.</p>
      {report.caught.length > 0 && <p>Handled well: {report.caught.map((c) => CUE[c].toLowerCase()).join("; ")}.</p>}
      {report.missed.length > 0 && <p className="font-bold text-red">Gave in when the caller did this: {report.missed.map((c) => CUE[c].toLowerCase()).join("; ")}.</p>}
      <p>{report.tip_en}</p>
    </div>
  );
}
