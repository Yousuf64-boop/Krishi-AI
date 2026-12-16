import { Bot, Send } from "lucide-react";
import { useRef, useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PageHeader, PanelCard } from "@/components/dashboard/primitives";
import { askAssistant, quickQuestions } from "@/services/assistant";

type Message = { role: "user" | "bot"; text: string; loading?: boolean };

function AssistantPanel() {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "bot",
      text: "Namaste! Ask about your latest field results, pending tasks or a crop like rice. Each answer lists its source.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = async (text?: string) => {
    const q = (text ?? input).trim();
    if (!q || loading) return;
    setInput("");

    const userMsg: Message = { role: "user", text: q };
    const botPlaceholder: Message = { role: "bot", text: "", loading: true };
    setMessages((m) => [...m, userMsg, botPlaceholder]);
    setLoading(true);

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const reply = await askAssistant(q, controller.signal);
      setMessages((m) => {
        const copy = [...m];
        copy[copy.length - 1] = { role: "bot", text: reply };
        return copy;
      });
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setMessages((m) => {
          const copy = [...m];
          copy[copy.length - 1] = {
            role: "bot",
            text: `Sorry, I couldn't reach the backend: ${(e as Error).message}`,
          };
          return copy;
        });
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8">
      <PageHeader
        title="KrishiBot Assistant"
        subtitle="Your records and crop notes · local AI summaries when enabled"
      />
      <PanelCard className="flex h-[70dvh] flex-col p-0 overflow-hidden">
        {/* Header */}
        <div className="flex items-center gap-2 border-b border-border bg-gradient-to-r from-primary/10 to-accent/10 px-4 py-3">
          <div className="grid h-9 w-9 place-items-center rounded-full gradient-primary">
            <Bot className="h-4 w-4 text-primary-foreground" />
          </div>
          <div>
            <div className="font-semibold">KrishiBot</div>
            <div className="text-xs text-muted-foreground">
              Account lookups · no treatment prescriptions
            </div>
          </div>
        </div>

        {/* Messages */}
        <div role="log" aria-live="polite" className="flex-1 space-y-3 overflow-y-auto p-4">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                m.role === "user"
                  ? "ml-auto gradient-primary text-primary-foreground"
                  : "bg-muted"
              }`}
            >
              {m.loading ? (
                <span className="inline-flex gap-1">
                  <span className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground" style={{ animationDelay: "0ms" }} />
                  <span className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground" style={{ animationDelay: "150ms" }} />
                  <span className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground" style={{ animationDelay: "300ms" }} />
                </span>
              ) : (
                m.text
              )}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* Quick questions */}
        <div className="flex flex-wrap gap-1 border-t border-border px-3 py-2">
          {quickQuestions.map((q) => (
            <button
              key={q}
              onClick={() => void send(q)}
              disabled={loading}
              className="rounded-full border border-border bg-background px-2.5 py-1 text-xs hover:bg-muted disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
          className="flex items-center gap-2 border-t border-border p-3"
        >
          <Input
            value={input}
            maxLength={500}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a farming question…"
            disabled={loading}
          />
          <Button
            type="submit"
            size="icon"
            disabled={loading || !input.trim()}
            className="gradient-primary text-primary-foreground"
            aria-label="Send"
          >
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </PanelCard>
    </div>
  );
}

export default AssistantPanel;
