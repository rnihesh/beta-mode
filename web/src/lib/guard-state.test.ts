import { describe, expect, it } from "vitest";
import { tokenFromHash } from "./api";
import type { RedFlag, ServerEvent } from "./contract";
import { type GuardState, idle, mark, next } from "./guard-state";

const line = (seq: number, text: string, is_final = true): ServerEvent => ({
  type: "transcript",
  segment: { seq, text, is_final, lang: "hi", speaker: null, start_ms: 0, end_ms: 0 },
});
const flag = (cue: RedFlag["cue"], quote: string): RedFlag => ({ cue, quote, segment_seq: null });

describe("guard state", () => {
  it("replaces a partial line with its final version", () => {
    const state = [line(0, "main CBI", false), line(1, "haan"), line(0, "main CBI se")].reduce<GuardState>(next, idle);
    expect(state.segments.map((s) => s.text)).toEqual(["main CBI se", "haan"]);
  });

  it("keeps the warning after the call ends", () => {
    const warning = { kind: "other", lang: "hi", text: "a", text_en: "b", audio: "" } as const;
    const verdict = {
      risk: 90, level: "danger", kind: null, flags: [], advisory: null, reason: "", engine: "rules", latency_ms: 0,
    } as const;
    const state = next(next(idle, { type: "warning", warning, verdict: { ...verdict, flags: [] } }), { type: "ended", call_id: "c" });
    expect(state.status).toBe("ended");
    expect(state.warning).toEqual(warning);
  });
});

describe("mark", () => {
  it("marks the quoted words only", () => {
    const parts = mark("Suniye. Phone mat kaatna. Haan?", [flag("isolation", "Phone mat kaatna.")]);
    expect(parts).toEqual([
      { text: "Suniye. ", hit: false },
      { text: "Phone mat kaatna.", hit: true },
      { text: " Haan?", hit: false },
    ]);
  });

  it("marks several quotes in one line", () => {
    const hits = mark("Phone mat kaatna. Haan. OTP batao.", [flag("credentials", "OTP batao."), flag("isolation", "Phone mat kaatna.")]);
    expect(hits.filter((p) => p.hit).map((p) => p.text)).toEqual(["Phone mat kaatna.", "OTP batao."]);
  });

  it("leaves other lines alone", () => {
    expect(mark("Namaste", [flag("money", "bhej do")])).toEqual([{ text: "Namaste", hit: false }]);
  });
});

it("reads the key after the #", () => {
  expect(tokenFromHash("#k=ab-c_1")).toBe("ab-c_1");
  expect(tokenFromHash("")).toBe("");
});
