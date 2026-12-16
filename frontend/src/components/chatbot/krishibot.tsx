import { useState } from "react";
import { useLocation } from "react-router-dom";
import { Bot, X } from "lucide-react";
import Chat from "./chat";

export function KrishiBot() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  if (pathname.startsWith("/dashboard/assistant")) return null;
  return (
    <>
      <button
        type="button"
        aria-label={open ? "Close KrishiBot" : "Open KrishiBot"}
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="fixed bottom-20 right-4 z-50 grid h-14 w-14 place-items-center rounded-full gradient-primary text-primary-foreground shadow-glow lg:bottom-6"
      >
        {open ? <X /> : <Bot />}
      </button>
      {open && (
        <aside
          aria-label="KrishiBot"
          className="fixed bottom-36 right-4 z-50 flex h-[min(36rem,calc(100dvh-10rem))] w-[25rem] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-3xl border bg-card shadow-xl lg:bottom-24"
        >
          <Chat />
        </aside>
      )}
    </>
  );
}
