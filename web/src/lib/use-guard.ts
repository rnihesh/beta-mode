"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { liveUrl } from "./api";
import type { Lang, ServerEvent } from "./contract";
import { type GuardState, idle, next } from "./guard-state";
import { type Mic, openMic } from "./mic";
import { hush, speak } from "./speak";
import { words } from "./words";

export function useGuard(token: string, lang: Lang) {
  const [state, setState] = useState<GuardState>(idle);
  const [level, setLevel] = useState(0);
  const parts = useRef<{ socket?: WebSocket; mic?: Mic; sound?: HTMLAudioElement; lock?: WakeLockSentinel }>({});
  const speaking = useRef(false);

  const release = useCallback(() => {
    const { socket, mic, sound, lock } = parts.current;
    parts.current = {};
    if (socket) {
      socket.onclose = socket.onmessage = null;
      socket.close();
    }
    mic?.stop();
    sound?.pause();
    void lock?.release().catch(() => undefined);
    setLevel(0);
  }, []);

  useEffect(() => () => { release(); hush(); }, [release]);

  const start = useCallback(async (sample?: string) => {
    release();
    setState({ ...idle, status: "connecting" });
    // Audio must be unlocked inside the tap, before anything is awaited.
    const sound = sample ? new Audio(`/api/samples/${sample}.wav`) : undefined;
    const socket = new WebSocket(liveUrl());
    parts.current = { socket, sound };
    const current = () => parts.current.socket === socket;

    if (!sample) {
      try {
        const mic = await openMic(
          (pcm, peak) => {
            setLevel(peak);
            if (socket.readyState === WebSocket.OPEN) socket.send(pcm);
          },
          () => speaking.current,
        );
        if (!current()) return mic.stop();
        parts.current.mic = mic;
      } catch {
        if (current()) release();
        return setState({ ...idle, error: words(lang).micBlocked });
      }
      navigator.wakeLock?.request("screen").then(
        (lock) => (current() ? (parts.current.lock = lock) : void lock.release()),
        () => undefined,
      );
    }

    const hello = () => {
      socket.send(JSON.stringify({ token }));
      socket.send(JSON.stringify({ type: "start", sample: sample ?? null }));
    };
    if (socket.readyState === WebSocket.OPEN) hello();
    else socket.onopen = hello;

    socket.onmessage = async ({ data }) => {
      const event = JSON.parse(data as string) as ServerEvent;
      setState((before) => next(before, event));
      if (event.type === "ready") void sound?.play().catch(() => undefined);
      if (event.type === "ended" || event.type === "error") release();
      if (event.type === "warning") {
        speaking.current = true;
        if (sound) sound.volume = 0.15;
        navigator.vibrate?.([300, 150, 300]);
        await speak(event.warning.text, event.warning.lang, event.warning.audio);
        if (sound) sound.volume = 1;
        speaking.current = false;
      }
    };
    socket.onclose = () => {
      release();
      setState((before) => ({ ...before, status: "ended", error: before.error ?? words(lang).lost }));
    };
  }, [lang, release, token]);

  const stop = useCallback(() => {
    const { socket, mic, sound } = parts.current;
    mic?.stop();
    sound?.pause();
    if (socket?.readyState === WebSocket.OPEN && !sound) {
      // Let the server finish the last words; it closes the socket when done.
      socket.send(JSON.stringify({ type: "stop" }));
      setLevel(0);
    } else {
      release();
      setState((before) => ({ ...before, status: "ended" }));
    }
  }, [release]);

  const reset = useCallback(() => { release(); hush(); setState(idle); }, [release]);

  return { state, level, start, stop, reset };
}
