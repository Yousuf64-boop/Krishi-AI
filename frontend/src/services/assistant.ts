import { api } from "./api";

export const quickQuestions = [
  "My latest recommendation",
  "Why that crop?",
  "What did LinUCB choose?",
  "My last NDVI",
  "My leaf scan",
  "My pending tasks",
  "Water needs for rice?",
];

export async function askAssistant(question: string, signal: AbortSignal) {
  const { data } = await api.post<{ answer: string; source: string; reference?: string }>(
    "/assistant",
    { question },
    { signal, timeout: 26000 },
  );
  return [data.answer, data.reference && "Reference: " + data.reference, "Source: " + data.source]
    .filter(Boolean)
    .join("\n\n");
}

export async function streamGemini(
  question: string,
  language: string,
  history: string[],
  signal: AbortSignal,
  onText: (s: string) => void,
) {
  const cookie = document.cookie
    .split("; ")
    .find((c) => c.startsWith("csrftoken="))
    ?.split("=")[1];
  const url = new URL((api.defaults.baseURL || "/api/v1") + "/assistant/stream", location.origin);
  if (url.origin !== location.origin) throw Error("Gemini chat requires the same-origin API.");
  const response = await fetch(url, {
    method: "POST",
    signal,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": cookie || "" },
    body: JSON.stringify({ question, language, history }),
  });
  if (!response.ok || !response.body) {
    const message = await response.json().catch(() => ({}));
    throw Error(message.error || "Chat unavailable. Refresh and sign in again.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "",
    answer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw Error(event.error);
        if (event.done) return answer;
        if (event.delta) {
          answer += event.delta;
          onText(answer);
        }
      }
      if (done) throw Error("The answer was interrupted. Please retry.");
    }
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}
