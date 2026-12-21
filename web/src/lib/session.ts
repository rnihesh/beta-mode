"use client";

import { useEffect, useState } from "react";
import { tokenFromHash } from "./api";

const KEY = "beta-mode-family";

export function saveSession(token: string) {
  localStorage.setItem(KEY, token);
}

export function endSession() {
  localStorage.removeItem(KEY);
}

/** The family page's sign-in, kept in this browser only. Undefined until read, "" when signed out. */
export function useSession(): [string | undefined, (token: string) => void] {
  const [token, setToken] = useState<string | undefined>(undefined);
  useEffect(() => {
    // Older family links carried the key after the #. Keep it once, then take it out of the address.
    const fromLink = tokenFromHash(location.hash);
    if (fromLink) {
      saveSession(fromLink);
      history.replaceState(null, "", location.pathname);
    }
    setToken(localStorage.getItem(KEY) ?? "");
  }, []);
  return [token, (next: string) => { if (next) saveSession(next); else endSession(); setToken(next); }];
}
