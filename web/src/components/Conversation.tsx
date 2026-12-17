"use client";

import { useEffect, useRef } from "react";
import type { RedFlag, TranscriptSegment } from "@/lib/contract";
import { mark } from "@/lib/guard-state";

/** The call as a chat: the caller on the left, the parent on the right. */
export function Conversation({ lines, flags, caller, parent, live = false }: {
  lines: TranscriptSegment[]; flags: RedFlag[]; caller: string; parent: string; live?: boolean;
}) {
  const end = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (live) end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [live, lines.length]);

  return (
    <ol className="space-y-1.5 text-lg">
      {lines.map((line, i) => {
        const mine = line.speaker === "parent";
        const first = line.speaker !== null && line.speaker !== lines[i - 1]?.speaker;
        return (
          <li key={line.seq} className={`flex flex-col ${mine ? "items-end" : "items-start"} ${first && i > 0 ? "pt-2" : ""}`}>
            {first && <span className="px-1 text-base text-quiet">{mine ? parent : caller}</span>}
            <p className={`bubble ${mine ? "bubble-parent" : "bubble-caller"} ${line.is_final ? "" : "opacity-60"}`}>
              {mark(line.text, mine ? [] : flags).map((part, n) => (part.hit ? <mark key={n}>{part.text}</mark> : part.text))}
            </p>
          </li>
        );
      })}
      <li ref={end} aria-hidden />
    </ol>
  );
}
