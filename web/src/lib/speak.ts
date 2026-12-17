import type { Lang } from "./contract";

let playing: HTMLAudioElement | null = null;

export function hush() {
  playing?.pause();
  playing = null;
  if (typeof speechSynthesis !== "undefined") speechSynthesis.cancel();
}

/** Says a line and resolves when it ends. Uses the recorded voice when there is one, then the
 *  device's own voice, then a tone, so a warning is never silent. */
export async function speak(text: string, lang: Lang, recording = ""): Promise<void> {
  hush();
  if (recording && (await playFile(recording))) return;
  if (await deviceVoice(text, lang)) return;
  await tone();
}

function playFile(url: string): Promise<boolean> {
  return new Promise((resolve) => {
    const audio = new Audio(url);
    playing = audio;
    audio.onended = audio.onpause = () => resolve(true);
    audio.onerror = () => resolve(false);
    audio.play().catch(() => resolve(false));
  });
}

async function findVoice(lang: Lang): Promise<SpeechSynthesisVoice | undefined> {
  const find = () => speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang));
  if (speechSynthesis.getVoices().length === 0) {
    // Browsers load voices late the first time.
    await new Promise((resolve) => {
      speechSynthesis.addEventListener("voiceschanged", resolve, { once: true });
      setTimeout(resolve, 400);
    });
  }
  return find();
}

async function deviceVoice(text: string, lang: Lang): Promise<boolean> {
  if (typeof speechSynthesis === "undefined") return false;
  const voice = await findVoice(lang);
  if (!voice) return false;
  return new Promise((resolve) => {
    const line = new SpeechSynthesisUtterance(text);
    line.voice = voice;
    line.lang = voice.lang;
    line.rate = 0.92;
    const limit = setTimeout(() => resolve(true), 4000 + text.length * 120);
    const end = (worked: boolean) => () => {
      clearTimeout(limit);
      resolve(worked);
    };
    line.onend = end(true);
    line.onerror = end(false);
    speechSynthesis.speak(line);
  });
}

function tone(): Promise<void> {
  return new Promise((resolve) => {
    const context = new AudioContext();
    const note = context.createOscillator();
    const volume = context.createGain();
    volume.gain.value = 0.25;
    note.frequency.setValueAtTime(660, 0);
    note.frequency.setValueAtTime(880, context.currentTime + 0.35);
    note.connect(volume).connect(context.destination);
    note.onended = () => {
      void context.close();
      resolve();
    };
    note.start();
    note.stop(context.currentTime + 0.8);
  });
}
