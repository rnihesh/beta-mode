"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api, tokenFromHash } from "./api";

/** The secret key from the page's link. Null until the browser has read it. */
export function useKey(): string | null {
  const [key, setKey] = useState<string | null>(null);
  useEffect(() => {
    const read = () => setKey(tokenFromHash(location.hash));
    read();
    addEventListener("hashchange", read);
    return () => removeEventListener("hashchange", read);
  }, []);
  return key;
}

/** Loads something and, with `every`, keeps it fresh while the page is visible. */
export function useApi<T>(path: string, token: string | null, every = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState(0);

  const reload = useCallback(async () => {
    if (token === null) return;
    try {
      setData(await api<T>(path, token));
      setError(null);
      setStatus(200);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Something went wrong. Reload the page.");
      setStatus(problem instanceof ApiError ? problem.status : 0);
    }
  }, [path, token]);

  useEffect(() => {
    void reload();
    if (!every) return;
    const timer = setInterval(() => document.visibilityState === "visible" && void reload(), every);
    return () => clearInterval(timer);
  }, [reload, every]);

  return { data, error, status, reload };
}
