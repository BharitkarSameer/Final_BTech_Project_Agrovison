import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { askHelper, helperHear, helperSpeak, savedFarm, type HelperTurn } from "./api";
import { normalizeLang, type Lang } from "./i18n";
import Icon from "./Icon";
import { LanguageButtons } from "./SiteChrome";
import { hush, listenInBrowser, readyToSpeak, record, say, type Listening } from "./voice";

const OPEN = "cropsense:ask";
const ERRORS = ["busy", "network", "missing_key", "slow", "rejected"];

/** Opens the helper from anywhere on the site. */
export const openAssistant = (voice = false) => window.dispatchEvent(new CustomEvent(OPEN, { detail: { voice } }));

type State = "idle" | "listening" | "hearing" | "thinking";
type Said = HelperTurn & { failed?: boolean; lang?: Lang };

export default function Assistant() {
  const { t, i18n } = useTranslation();
  const lang = normalizeLang(i18n.resolvedLanguage || i18n.language);
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Said[]>([]);
  const [text, setText] = useState("");
  const [words, setWords] = useState("");
  const [state, setState] = useState<State>("idle");
  const [aloud, setAloud] = useState(true);
  const [speaking, setSpeaking] = useState<number | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const ear = useRef<Listening | null>(null);
  const visit = useRef(0);
  const log = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLInputElement>(null);
  const noBrowserEar = useRef(false);
  const now = useRef({ lang, turns, aloud });
  now.current = { lang, turns, aloud };

  useEffect(() => {
    const show = (e: Event) => {
      setOpen(true);
      if ((e as CustomEvent<{ voice: boolean }>).detail.voice) void listen();
    };
    window.addEventListener(OPEN, show);
    return () => window.removeEventListener(OPEN, show);
  }, []);
  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [turns, words, state]);
  useEffect(() => {
    if (!open) return;
    if (window.matchMedia("(min-width: 901px)").matches) box.current?.focus();
    const key = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [open]);

  useEffect(() => {
    // Changed while the microphone is on: start again, now expecting the new language.
    if (state !== "listening") return;
    const me = ++visit.current;
    ear.current?.cancel();
    const wait = setTimeout(() => me === visit.current && void listen(), 300); // the browser needs a moment to let go of the microphone
    return () => clearTimeout(wait);
  }, [lang]);

  function close() {
    visit.current++; // an answer still on its way must not start talking after the farmer left
    ear.current?.cancel();
    hush();
    setSpeaking(null);
    setState("idle");
    setWords("");
    setOpen(false);
  }

  async function read(i: number, what: string, its: Lang) {
    setSpeaking(i);
    try {
      await say(what, its, helperSpeak);
    } catch {
      setNote("ask.noVoice");
    }
    setSpeaking((x) => (x === i ? null : x));
  }

  async function send(question: string, spoken: boolean) {
    const q = question.trim().slice(0, 600);
    if (!q) return;
    const me = ++visit.current;
    const its = now.current.lang;
    const past = now.current.turns.filter((x) => !x.failed);
    const next: Said[] = [...past, { who: "farmer", text: q }];
    setTurns(next);
    setText("");
    setNote(null);
    setState("thinking");
    try {
      const answer = await askHelper(next.slice(-9).filter((x, i) => i > 0 || x.who === "farmer"), its, savedFarm());
      if (me !== visit.current) return;
      setTurns([...next, { who: "helper", text: answer, lang: its }]);
      setState("idle");
      if (spoken && now.current.aloud) void read(next.length, answer, its);
    } catch (e) {
      if (me !== visit.current) return;
      const key = (e as Error).message.replace("assistant.", "");
      setTurns([...past, { who: "farmer", text: q, failed: true }]);
      setNote(`ask.errors.${ERRORS.includes(key) ? key : "failed"}`);
      setText(q);
      setState("idle");
    }
  }

  async function listen() {
    readyToSpeak();
    hush();
    setSpeaking(null);
    setNote(null);
    setWords("");
    const me = ++visit.current;
    const done = (heard: string) => {
      if (me !== visit.current) return;
      setWords("");
      if (heard.trim()) void send(heard, true);
      else {
        setState("idle");
        setNote("ask.notHeard");
      }
    };
    const fail = (key: string) => {
      if (me !== visit.current) return;
      setState("idle");
      setNote(key);
    };
    const useRecorder = async () => {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") return fail("ask.noMic");
      try {
        const r = await record(async (wav) => {
          if (me !== visit.current) return;
          if (!wav) return fail("ask.notHeard");
          setState("hearing");
          try {
            done(await helperHear(wav, now.current.lang));
          } catch {
            fail("ask.errors.hear");
          }
        });
        if (me !== visit.current) return r.cancel();
        ear.current = r;
        setState("listening");
      } catch {
        fail("ask.micBlocked");
      }
    };
    setState("listening");
    const here = noBrowserEar.current
      ? null
      : listenInBrowser(now.current.lang, {
          onWords: (w) => me === visit.current && setWords(w),
          onDone: done,
          onFail: (why) => {
            if (me !== visit.current) return;
            if (why === "blocked") return fail("ask.micBlocked");
            noBrowserEar.current = true; // some browsers offer it but cannot reach the service behind it
            void useRecorder();
          },
        });
    if (here) ear.current = here;
    else await useRecorder();
  }

  function mic() {
    if (state === "listening") ear.current?.stop();
    else void listen();
  }

  const busy = state === "thinking" || state === "hearing";
  const farm = open && Boolean(savedFarm());
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!busy && state !== "listening") void send(text, false);
  };

  if (!open) {
    return (
      <button type="button" className="ask-fab" aria-label={t("ask.button")} onClick={() => setOpen(true)}>
        <Icon name="mic" size={24} />
        <span>{t("ask.button")}</span>
      </button>
    );
  }
  return (
    <section className="ask" role="dialog" aria-label={t("ask.title")}>
      <header>
        <div>
          <h2>{t("ask.title")}</h2>
          <p>{t(farm ? "ask.knows" : "ask.sub")}</p>
        </div>
        <button type="button" className="ask-x" onClick={close} aria-label={t("ask.close")}><Icon name="close" /></button>
      </header>

      <div className="ask-log" ref={log} aria-live="polite">
        {turns.length === 0 && state === "idle" && (
          <div className="ask-start">
            <p>{t("ask.hello")}</p>
            {[1, 2, 3, 4].map((n) => (
              <button key={n} type="button" onClick={() => void send(t(`ask.try${n}`), false)}>{t(`ask.try${n}`)}</button>
            ))}
          </div>
        )}
        {turns.map((x, i) => (
          <div key={i} className={`ask-turn ${x.who}`}>
            <p>{x.text}</p>
            {x.who === "helper" && (
              <button type="button" onClick={() => (speaking === i ? (hush(), setSpeaking(null)) : (readyToSpeak(), void read(i, x.text, x.lang ?? lang)))}>
                <Icon name={speaking === i ? "stop" : "sound"} size={17} /> {t(speaking === i ? "ask.stop" : "ask.listen")}
              </button>
            )}
          </div>
        ))}
        {state === "listening" && words && <div className="ask-turn farmer soft"><p>{words}</p></div>}
        {busy && <p className="ask-wait" role="status"><i /><i /><i /> {t(state === "hearing" ? "ask.hearing" : "ask.thinking")}</p>}
        {note && <p className="error small" role="alert">{t(note)}</p>}
      </div>

      <div className="ask-foot">
        <div className="ask-lang">
          <span>{t("ask.language")}</span>
          <LanguageButtons full disabled={busy} />
        </div>
        <button type="button" className={`ask-mic ${state === "listening" ? "on" : ""}`} onClick={mic} disabled={busy} aria-pressed={state === "listening"}>
          <Icon name={state === "listening" ? "stop" : "mic"} size={26} />
          <span>{t(state === "listening" ? "ask.speakNow" : "ask.tap")}</span>
        </button>
        <form onSubmit={submit}>
          <label className="sr" htmlFor="ask-text">{t("ask.type")}</label>
          <input id="ask-text" ref={box} autoComplete="off" maxLength={600} value={text} placeholder={t("ask.type")} onChange={(e) => setText(e.target.value)} />
          <button type="submit" disabled={!text.trim() || busy || state === "listening"} aria-label={t("ask.send")}><Icon name="send" size={20} /></button>
        </form>
        <label className="ask-aloud">
          <input type="checkbox" checked={aloud} onChange={(e) => { setAloud(e.target.checked); if (!e.target.checked) { hush(); setSpeaking(null); } }} />
          {t("ask.aloud")}
        </label>
        <p className="muted">{t("ask.privacy")}</p>
      </div>
    </section>
  );
}
