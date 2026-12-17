"use client";

import { Problem, Shell } from "@/components/Shell";
import { useApi } from "@/lib/use-link";

type Row = { n: number; recall: number; false_positive_rate: number; median_lines_heard_before_warning?: number | null };
type Results = { messages: Record<string, Row>; calls: Record<string, Row>; team_calls: Record<string, Row>; model?: string };

const NAME: Record<string, string> = {
  "keyword list": "Keyword list",
  "plain prompt": "Same AI model, one-line prompt",
  "beta mode, patterns only": "Beta Mode, patterns only",
  "beta mode, offline": "Beta Mode, offline",
  "beta mode with prism": "Beta Mode, fast check only",
  "beta mode with prism and luna": "Beta Mode",
};
const percent = (value: number) => `${Math.round(value * 100)}%`;

function Table({ title, rows, about }: { title: string; rows: Record<string, Row>; about: string }) {
  const any = Object.values(rows)[0];
  return (
    <section className="space-y-3">
      <h2 className="text-2xl font-bold">{title}</h2>
      <p className="max-w-[65ch] text-quiet">{any.n} tested. {about}</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-lg text-left">
          <thead><tr className="border-b-2 border-ink"><th className="py-2 font-semibold">Method</th><th className="py-2 text-right font-semibold">Scams caught</th><th className="py-2 text-right font-semibold">False alarms</th></tr></thead>
          <tbody>
            {Object.entries(rows).map(([name, row]) => (
              <tr key={name} className={`border-b border-line ${name.startsWith("beta") ? "font-bold" : ""}`}>
                <td className="py-3">{NAME[name] ?? name}</td>
                <td className="py-3 text-right tabular-nums">{percent(row.recall)}</td>
                <td className="py-3 text-right tabular-nums">{percent(row.false_positive_rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function Page() {
  const { data, error } = useApi<Results>("/benchmark", "");
  return (
    <Shell>
      <h1 className="pt-4 font-sign text-4xl">How well it works</h1>
      <p className="mt-2 max-w-[65ch] text-lg">A good guard catches scams without crying wolf, so both columns matter.</p>
      {error && <div className="mt-6"><Problem>{error}</Problem></div>}
      {data && (
        <div className="mt-10 space-y-12">
          <Table title="Calls in eleven languages" rows={data.calls} about="Ten in each language, half of them scams, written by an AI model that never saw how Beta Mode works. Kept apart from the calls used for tuning." />
          <Table title="Tricky calls" rows={data.team_calls} about="Half are ordinary calls that mention police, OTPs or accidents. We wrote these ourselves, so they flatter us." />
          <Table title="Messages" rows={data.messages} about="Hindi, English and Hinglish messages from a public dataset, kept apart from the ones used for tuning." />
          <p className="max-w-[65ch] text-quiet">
            These messages and calls are written, not recorded from real victims, so real results will differ. Dataset:{" "}
            <a className="link" href="https://huggingface.co/datasets/Ridham115/indian-scam-sms-synthetic-audited" rel="noreferrer">Indian Scam SMS (synthetic, audited)</a>, CC BY 4.0.
          </p>
        </div>
      )}
    </Shell>
  );
}
