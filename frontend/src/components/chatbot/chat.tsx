import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Mic, Send, Square, Volume2, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/services/api";
import { askAssistant, quickQuestions, streamGemini } from "@/services/assistant";

type Turn = { question: string; answer: string; mode: string; lang: string; error?: string };
type Recognition = {
  lang: string;
  start: () => void;
  abort: () => void;
  onresult: (e: { results: { transcript: string }[][] }) => void;
  onerror: (e: { error: string }) => void;
  onend: () => void;
};
type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
const voiceWindow = window as SpeechWindow;
const Recognizer = voiceWindow.SpeechRecognition || voiceWindow.webkitSpeechRecognition;
const languages = {
  "en-IN": { name: "English", prompt: "Ask about farming…", sample: "How do I interpret low NDVI?" },
  "bn-IN": { name: "বাংলা", prompt: "কৃষি সম্পর্কে প্রশ্ন করুন…", sample: "ধানের জন্য কতটা জল দরকার?" },
  "hi-IN": { name: "हिन्दी", prompt: "खेती के बारे में पूछें…", sample: "कम एनडीवीआई का क्या मतलब है?" },
};

export default function Chat() {
  const { i18n } = useTranslation();
  const [lang, setLang] = useState<keyof typeof languages>(() =>
    i18n.language.startsWith("bn") ? "bn-IN" : i18n.language.startsWith("hi") ? "hi-IN" : "en-IN",
  );
  const [ai, select] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [loading, busy] = useState(false);
  const [listening, listen] = useState(false);
  const [speaking, speak] = useState(false);
  const [notice, notify] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const pending = useRef<AbortController | null>(null);
  const rec = useRef<Recognition | null>(null);
  const config = useQuery({
    queryKey: ["connections"],
    queryFn: async () => (await api.get<Record<string, boolean>>("/connections")).data,
    staleTime: 30000,
  });
  const mode = ai ? "Gemini" : "Farm records";
  const options = languages[lang];
  function stop() {
    rec.current?.abort();
    rec.current = null;
    listen(false);
    window.speechSynthesis?.cancel();
    speak(false);
  }
  useEffect(
    () => () => {
      pending.current?.abort();
      rec.current?.abort();
      window.speechSynthesis?.cancel();
    },
    [],
  );
  useEffect(() => {
    if (bottom.current) bottom.current.scrollTop = bottom.current.scrollHeight;
  }, [turns]);
  function dictate() {
    if (listening) {
      stop();
      return;
    }
    stop();
    notify("");
    if (!Recognizer) {
      notify("Voice input unavailable in this browser. Type your question instead.");
      return;
    }
    try {
      const r = new Recognizer();
      rec.current = r;
      r.lang = lang;
      r.onresult = (e) => {
        if (rec.current === r) setInput(e.results[0][0].transcript.slice(0, 500));
      };
      r.onend = () => {
        if (rec.current === r) {
          listen(false);
          rec.current = null;
        }
      };
      r.onerror = (e) => {
        if (e.error !== "aborted")
          notify("Speech input unavailable. Check microphone access, connection and language.");
      };
      listen(true);
      r.start();
    } catch {
      listen(false);
      notify("Microphone unavailable. Check browser permissions.");
    }
  }
  function read(t: Turn) {
    const active = speaking;
    stop();
    notify("");
    if (active) return;
    if (!window.speechSynthesis) {
      notify("This device does not support speech output.");
      return;
    }
    const voiceLang = t.mode === "Gemini" ? t.lang : "en-IN";
    const u = new SpeechSynthesisUtterance(t.answer.split("\n\nSource:")[0].slice(0, 3500));
    u.lang = voiceLang;
    const voices = speechSynthesis.getVoices();
    const choice =
      voices.find((v) => v.lang === voiceLang) ||
      voices.find((v) => v.lang.startsWith(voiceLang.slice(0, 2)));
    if (!choice && voices.length) {
      notify("No matching speech voice installed for " + voiceLang + ".");
      return;
    }
    if (choice) u.voice = choice;
    u.onend = () => speak(false);
    u.onerror = () => {
      speak(false);
      notify("Speech playback ended or the voice is unavailable.");
    };
    speak(true);
    speechSynthesis.speak(u);
  }
  async function send(value: string) {
    const q = value.trim();
    if (!q || pending.current) return;
    stop();
    notify("");
    setInput("");
    busy(true);
    const ctrl = new AbortController();
    pending.current = ctrl;
    const previous = turns
      .filter((t) => t.mode === "Gemini" && !t.error && t.lang === lang)
      .slice(-3)
      .flatMap((t) => [t.question, t.answer.slice(0, 2000)]);
    const turn = { question: q, answer: "", mode, lang };
    setTurns((t) => [...t, turn]);
    const update = (answer: string, error?: string) =>
      setTurns((t) => [...t.slice(0, -1), { ...turn, answer, error }]);
    try {
      const answer = ai
        ? await streamGemini(q, lang, previous, ctrl.signal, update)
        : await askAssistant(q, ctrl.signal);
      update(answer);
    } catch (e) {
      update("", ctrl.signal.aborted ? "Stopped." : (e as Error).message);
    } finally {
      busy(false);
      pending.current = null;
    }
  }
  const prompts = ai ? [options.sample] : quickQuestions;
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="space-y-2 border-b p-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="rounded-lg bg-muted p-1">
            {["Farm records", "Gemini"].map((name, i) => (
              <button
                type="button"
                key={name}
                aria-pressed={mode === name}
                disabled={loading}
                onClick={() => {
                  stop();
                  notify("");
                  select(!!i);
                  setInput("");
                }}
                className={
                  "rounded-md px-2 py-1 text-xs font-semibold " +
                  (mode === name ? "bg-card shadow-sm" : "text-muted-foreground")
                }
              >
                {name}
              </button>
            ))}
          </div>
          <select
            aria-label="Voice and response language"
            disabled={loading}
            className="rounded-lg border bg-background p-1.5 text-sm"
            value={lang}
            onChange={(e) => {
              stop();
              notify("");
              setLang(e.target.value as keyof typeof languages);
            }}
          >
            {Object.entries(languages).map(([code, o]) => (
              <option key={code} value={code}>
                {o.name}
              </option>
            ))}
          </select>
          {turns.length > 0 && (
            <button
              className="ml-auto text-xs underline"
              disabled={loading}
              onClick={() => {
                stop();
                setTurns([]);
                notify("");
              }}
            >
              Clear
            </button>
          )}
        </div>
        <p className="text-xs text-muted-foreground">
          {ai
            ? config.data?.gemini === false
              ? "Set GEMINI_API_KEY on the server and restart."
              : "Sends your question and up to three previous Gemini exchanges to Google. Exclude private details. Verify advice."
            : "Look up your account here. Select Gemini for general farming questions in all three languages."}
        </p>
      </div>
      <div
        ref={bottom}
        role="log"
        aria-live="polite"
        className="min-h-0 flex-1 space-y-3 overflow-auto p-4 text-sm"
      >
        {!turns.length && (
          <div className="max-w-lg space-y-2">
            <strong>{ai ? options.prompt : "What would you like to check?"}</strong>
            <p className="text-muted-foreground">
              {ai
                ? "Gemini has no access to your saved records."
                : "Ask about your last crop ranking, vegetation reading, leaf scan or tasks."}
            </p>
          </div>
        )}
        {turns.map((t, i) => (
          <div className="space-y-2" key={i}>
            <div className="ml-auto w-fit max-w-[90%] break-words rounded-2xl bg-primary px-3 py-2 text-primary-foreground">
              {t.question}
            </div>
            <div className="max-w-[96%] whitespace-pre-wrap break-words rounded-2xl bg-muted p-3">
              <div className="mb-1 text-xs font-semibold text-muted-foreground">{t.mode}</div>
              {t.error ? (
                <p role="alert" className="text-destructive">
                  {t.error}
                </p>
              ) : (
                t.answer || "…"
              )}
              {t.answer && !loading && (
                <button
                  className="mt-2 flex items-center gap-1 text-xs text-primary"
                  onClick={() => read(t)}
                >
                  <Volume2 size={15} />
                  {speaking ? "Stop reading" : "Read aloud"}
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="flex shrink-0 gap-1 overflow-x-auto border-t p-2">
        {prompts.map((q) => (
          <button
            type="button"
            key={q}
            disabled={loading || listening}
            className="shrink-0 rounded-full border px-2 py-1 text-xs hover:bg-muted"
            onClick={() => send(q)}
          >
            {q}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="space-y-2 p-3 pt-1"
      >
        {notice && (
          <p role="status" className="text-xs">
            {notice}
          </p>
        )}
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant={listening ? "default" : "outline"}
            size="icon"
            aria-label={listening ? "Stop listening" : "Start voice input"}
            disabled={loading}
            onClick={dictate}
          >
            {listening ? <Square /> : <Mic />}
          </Button>
          <Input
            aria-label="Question"
            className="min-w-0 flex-1"
            maxLength={500}
            disabled={loading || listening}
            placeholder={listening ? "Listening…" : options.prompt}
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          {loading ? (
            <Button
              key="stop"
              type="button"
              aria-label="Stop response"
              onClick={() => pending.current?.abort()}
            >
              <X size={16} />
            </Button>
          ) : (
            <Button
              key="send"
              type="submit"
              size="icon"
              aria-label="Send"
              disabled={!input.trim() || listening}
            >
              <Send />
            </Button>
          )}
        </div>
        <p className="text-[11px] text-muted-foreground">
          Browser voice services may process audio online. Review before sending.
        </p>
      </form>
    </div>
  );
}
