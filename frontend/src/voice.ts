import type { Lang } from "./i18n";

const LOCALE: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };
const MAX_MS = 30000;
const QUIET_MS = 1800;

type Recogniser = {
  lang: string;
  interimResults: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
};

export type Listening = { stop: () => void; cancel: () => void };
type Handlers = { onWords: (text: string) => void; onDone: (text: string) => void; onFail: (why: "blocked" | "unavailable") => void };

/** The browser's own speech recognition, where there is one. It shows words while the farmer speaks. */
export function listenInBrowser(lang: Lang, h: Handlers): Listening | null {
  const w = window as unknown as { SpeechRecognition?: new () => Recogniser; webkitSpeechRecognition?: new () => Recogniser };
  const Kind = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  if (!Kind) return null;
  const r = new Kind();
  let text = "";
  let over = false;
  const finish = (act: () => void) => {
    if (over) return;
    over = true;
    act();
  };
  r.lang = LOCALE[lang];
  r.interimResults = true;
  r.onresult = (e) => {
    text = Array.from(e.results, (x) => x[0].transcript).join(" ").trim();
    h.onWords(text);
  };
  r.onerror = (e) => {
    if (e.error === "no-speech") return; // onend follows
    finish(() => h.onFail(e.error === "not-allowed" ? "blocked" : "unavailable"));
  };
  r.onend = () => finish(() => h.onDone(text));
  try {
    r.start();
  } catch {
    return null;
  }
  return { stop: () => r.stop(), cancel: () => finish(() => r.abort()) };
}

/** Speech as 16 kHz WAV, which every speech service reads whatever the phone records in. */
async function toWav(recording: Blob): Promise<Blob> {
  const ctx = new AudioContext();
  const sound = await ctx.decodeAudioData(await recording.arrayBuffer());
  void ctx.close();
  const rate = 16000;
  const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(sound.duration * rate)), rate);
  const src = off.createBufferSource();
  src.buffer = sound;
  src.connect(off.destination);
  src.start();
  const data = (await off.startRendering()).getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + data.length * 2));
  const word = (at: number, s: string) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  word(0, "RIFF");
  view.setUint32(4, 36 + data.length * 2, true);
  word(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  word(36, "data");
  view.setUint32(40, data.length * 2, true);
  data.forEach((v, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true));
  return new Blob([view], { type: "audio/wav" });
}

/** Records until the farmer stops talking, taps again, or 30 seconds pass. Rejects when the microphone is refused. */
export async function record(onDone: (wav: Blob | null) => void): Promise<Listening> {
  const mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const rec = new MediaRecorder(mic);
  const bits: Blob[] = [];
  let dropped = false;
  let spoke = false;
  let quietSince = Date.now();
  const ctx = new AudioContext();
  const meter = ctx.createAnalyser();
  ctx.createMediaStreamSource(mic).connect(meter);
  const wave = new Uint8Array(meter.fftSize);
  const started = Date.now();
  const watch = setInterval(() => {
    meter.getByteTimeDomainData(wave);
    const loud = Math.sqrt(wave.reduce((s, v) => s + (v - 128) ** 2, 0) / wave.length) > 4;
    if (loud) {
      spoke = true;
      quietSince = Date.now();
    }
    if (Date.now() - started > MAX_MS || (spoke && Date.now() - quietSince > QUIET_MS)) stop();
  }, 120);
  const stop = () => rec.state !== "inactive" && rec.stop();
  rec.ondataavailable = (e) => bits.push(e.data);
  rec.onstop = () => {
    clearInterval(watch);
    mic.getTracks().forEach((x) => x.stop());
    void ctx.close();
    if (dropped) return;
    toWav(new Blob(bits, { type: rec.mimeType })).then(onDone, () => onDone(null));
  };
  rec.start();
  return {
    stop,
    cancel: () => {
      dropped = true;
      stop();
    },
  };
}

let player: HTMLAudioElement | null = null;
let turn = 0;

/** Phones only allow sound that began with a tap, so the player is opened during the tap and used later. */
export function readyToSpeak() {
  player ??= new Audio();
  player.src = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  player.play().catch(() => undefined);
}

export function hush() {
  turn++;
  window.speechSynthesis?.cancel();
  player?.pause();
}

async function voiceFor(lang: Lang) {
  const synth = window.speechSynthesis;
  if (!synth) return null;
  let all = synth.getVoices();
  if (!all.length) {
    await new Promise((r) => {
      synth.onvoiceschanged = r;
      setTimeout(r, 400);
    });
    all = synth.getVoices();
  }
  const fit = all.filter((v) => v.lang.toLowerCase().replace("_", "-").startsWith(lang));
  return fit.find((v) => v.lang.toLowerCase().endsWith("in")) ?? fit[0] ?? null;
}

/** Reads text aloud with the phone's own voice, or with one from our server when the phone has none for the language. */
export async function say(text: string, lang: Lang, fromServer: (text: string, lang: Lang) => Promise<Blob>): Promise<void> {
  hush();
  const mine = turn;
  const voice = await voiceFor(lang);
  if (mine !== turn) return;
  if (voice) {
    // Long text in one piece stops half way in some browsers, so it goes sentence by sentence.
    const parts = text.match(/[^.!?।\n]+(?:\.(?=\d)[^.!?।\n]+)*[.!?।]*/g) ?? [text];
    for (const part of parts) {
      if (mine !== turn) return;
      await new Promise<void>((done) => {
        const u = new SpeechSynthesisUtterance(part.trim());
        u.voice = voice;
        u.lang = voice.lang;
        u.rate = 0.95;
        u.onend = u.onerror = () => done();
        window.speechSynthesis.speak(u);
      });
    }
    return;
  }
  const url = URL.createObjectURL(await fromServer(text, lang));
  if (mine !== turn) return URL.revokeObjectURL(url);
  player ??= new Audio();
  const p = player;
  p.src = url;
  await p.play();
  await new Promise((done) => {
    p.onended = p.onpause = done;
  });
  URL.revokeObjectURL(url);
}
