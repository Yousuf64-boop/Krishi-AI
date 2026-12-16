import { motion } from "framer-motion";
import { Bot, Send, X } from "lucide-react";
import { useState, useRef, useEffect } from "react";
import {askAssistant, quickQuestions} from "@/services/assistant";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function KrishiBot() {
  const [busy,setBusy] = useState(false);
  const pending=useRef(false);
  const request=useRef<AbortController|null>(null);
  const bottom=useRef<HTMLDivElement>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<{ role: "user" | "bot"; text: string }[]>([
    { role: "bot", text: "Namaste! I'm KrishiBot. Ask about your scans, NDVI, tasks or crop rankings." },
  ]);
  const [input, setInput] = useState("");

  useEffect(()=>{if(open) bottom.current?.scrollIntoView({block:"nearest"});},[open,messages,busy]);
  const send = async (text?: string) => {
    const question=(text ?? input).trim();
    if(!question || question.length>500 || pending.current)return;
    pending.current=true;setBusy(true);setInput("");
    setMessages(m=>[...m,{role:"user",text:question}]);
    const controller=new AbortController();request.current=controller;
    try {const reply=await askAssistant(question,controller.signal);if(!controller.signal.aborted)setMessages(m=>[...m,{role:"bot",text:reply}]);}
    catch(e){if(!controller.signal.aborted)setMessages(m=>[...m,{role:"bot",text:`Unable to get guidance: ${(e as Error).message}`}]);}
    finally{pending.current=false;if(!controller.signal.aborted)setBusy(false);}
  };

  return (
    <>
      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => setOpen((v) => !v)}
        aria-label={open ? "Close KrishiBot" : "Open KrishiBot"}
        aria-expanded={open}
        className="fixed bottom-20 right-4 z-50 grid h-14 w-14 place-items-center rounded-full gradient-primary text-primary-foreground shadow-glow lg:bottom-6"
      >
        {open ? <X className="h-6 w-6" /> : <Bot className="h-6 w-6" />}
      </motion.button>

      {open && (
        <motion.div
          initial={{ opacity: 0, y: 20, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          className="fixed bottom-36 right-4 z-50 flex h-[min(28rem,calc(100dvh-10rem))] w-[22rem] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-3xl border border-border bg-card shadow-card-elegant lg:bottom-24"
        >
          <div className="flex items-center gap-2 border-b border-border bg-gradient-to-r from-primary/10 to-accent/10 px-4 py-3">
            <div className="grid h-8 w-8 place-items-center rounded-full gradient-primary">
              <Bot className="h-4 w-4 text-primary-foreground" />
            </div>
            <div>
              <div className="text-sm font-semibold">KrishiBot</div>
              <div className="text-[10px] text-muted-foreground">Farm records & crop guidance</div>
            </div>
          </div>

          <div role="log" aria-live="polite" className="flex-1 space-y-3 overflow-y-auto p-4">
            {messages.map((m, i) => (
              <div
                key={i}
                className={`whitespace-pre-wrap max-w-[85%] rounded-2xl px-3 py-2 text-sm ${
                  m.role === "user"
                    ? "ml-auto gradient-primary text-primary-foreground"
                    : "bg-muted text-foreground"
                }`}
              >
                {m.text}
              </div>
            ))}
            {busy && <p className="text-xs">Getting guidance…</p>}<div ref={bottom}/>
          </div>

          <div className="flex flex-wrap gap-1 border-t border-border px-3 py-2">
            {quickQuestions.map((q) => (
              <button
                key={q}
                type="button" disabled={busy} onClick={() => void send(q)}
                className="rounded-full border border-border bg-background px-2 py-1 text-[11px] hover:bg-muted"
              >
                {q}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void send();
            }}
            className="flex items-center gap-2 border-t border-border p-3"
          >
            <Input
              value={input} maxLength={500} disabled={busy} aria-label="Question"
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask anything…"
              className="flex-1"
            />
            <Button type="submit" disabled={busy || !input.trim()} aria-label="Send" size="icon" className="shrink-0 gradient-primary text-primary-foreground">
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </motion.div>
      )}
    </>
  );
}
