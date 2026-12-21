import type { Lang, MessageCheck, Parent, Timeline, Warning, DrillInvite, DrillReport, Family } from "./contract";

export class ApiError extends Error {
  constructor(message: string, readonly status = 0) {
    super(message);
  }
}

const FALLBACK = "Beta Mode can't be reached. Check the internet and try again.";

export async function api<T>(
  path: string,
  token: string,
  options: { method?: string; body?: unknown; file?: File } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (options.file) {
    body = new FormData();
    body.append("file", options.file);
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  let reply: Response;
  try {
    reply = await fetch(`/api${path}`, { method: options.method ?? (body ? "POST" : "GET"), headers, body });
  } catch {
    throw new ApiError(FALLBACK);
  }
  if (!reply.ok) {
    const problem = await reply.json().catch(() => null);
    throw new ApiError(typeof problem?.detail === "string" ? problem.detail : FALLBACK, reply.status);
  }
  return reply.status === 204 ? (undefined as T) : reply.json();
}

export type FamilyPage = { timeline: Timeline; telegram_link: string | null;
  backup_telegram_link: string | null; email_ready: boolean };
export type GuardInfo = {
  parent: Omit<Parent, "guard_token">;
  guardian_name: string;
  live_ready: boolean;
  screenshots_ready: boolean;
  samples: { id: string; title: string; is_scam: boolean }[];
  invites: DrillInvite[];
};
export type CheckReply = {
  check: MessageCheck;
  warning: Warning | null;
  told: { name: string; delivered: boolean } | null;
};
export type DrillTurn = { say: string; say_en: string; lang: Lang; audio: string; done: boolean; report: DrillReport };
export type ReportDraft = {
  medium: Medium;
  category: string;
  sender: string;
  happened_on: string;
  happened_at: string;
  details: string;
  phone_numbers: string[];
  links: string[];
  needs_screenshot: boolean;
  too_old: boolean;
  chakshu_url: string;
  ncrp_url: string;
  sms_1909: string;
};
export type Medium = "Call" | "SMS" | "WhatsApp";
export type Script = { id: string; title: string; about: string };
export type SignedIn = { token: string; family: Family };

/** Links keep their secret after the #, so it never reaches a server log. */
export function tokenFromHash(hash: string): string {
  return new URLSearchParams(hash.replace(/^#/, "")).get("k") ?? "";
}

export function liveUrl(): string {
  if (process.env.NEXT_PUBLIC_LIVE_URL) return process.env.NEXT_PUBLIC_LIVE_URL;
  // The dev server doesn't pass sockets through, so go straight to the API.
  if (process.env.NODE_ENV === "development") return `ws://${location.hostname}:4128/api/live`;
  return `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/live`;
}
