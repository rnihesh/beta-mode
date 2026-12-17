import type { RedFlag, ServerEvent, TranscriptSegment, Verdict, Warning } from "./contract";

export type GuardState = {
  status: "idle" | "connecting" | "listening" | "ended";
  segments: TranscriptSegment[];
  verdict: Verdict | null;
  warning: Warning | null;
  told: { name: string; delivered: boolean } | null;
  error: string | null;
};

export const idle: GuardState = {
  status: "idle", segments: [], verdict: null, warning: null, told: null, error: null,
};

/** Applies one event from the server. Partial lines replace earlier ones with the same number. */
export function next(state: GuardState, event: ServerEvent): GuardState {
  switch (event.type) {
    case "ready":
      return { ...state, status: "listening" };
    case "transcript": {
      const rest = state.segments.filter((s) => s.seq !== event.segment.seq);
      return { ...state, segments: [...rest, event.segment].sort((a, b) => a.seq - b.seq) };
    }
    case "verdict":
      return { ...state, verdict: event.verdict };
    case "warning":
      return { ...state, warning: event.warning, verdict: event.verdict };
    case "alert":
      return { ...state, told: { name: event.guardian_name, delivered: event.delivered } };
    case "error":
      return { ...state, status: "ended", error: event.message };
    case "ended":
      return { ...state, status: "ended" };
    default:
      return state;
  }
}

/** Splits a line so the words that caused a flag can be marked. */
export function mark(text: string, flags: RedFlag[]): { text: string; hit: boolean }[] {
  const quotes = flags.map((f) => f.quote).filter((q) => q && text.includes(q));
  const at = Math.min(...quotes.map((q) => text.indexOf(q)));
  const quote = quotes.filter((q) => text.indexOf(q) === at).sort((a, b) => b.length - a.length)[0];
  if (!quote) return text ? [{ text, hit: false }] : [];
  return [
    { text: text.slice(0, at), hit: false },
    { text: quote, hit: true },
    ...mark(text.slice(at + quote.length), flags),
  ].filter((part) => part.text);
}
