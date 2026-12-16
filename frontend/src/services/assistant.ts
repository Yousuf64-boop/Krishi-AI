import { api } from "./api";

export const quickQuestions = [
  "My latest recommendation", "Why that crop?", "My last NDVI", "My leaf scan",
  "My pending tasks", "Water needs for rice?"
];

export async function askAssistant(question:string, signal:AbortSignal) {
  const {data} = await api.post<{answer:string; source:string; reference?:string}>(
    "/assistant", {question}, {signal, timeout:26000}
  );
  return [data.answer, data.reference && "Reference: "+data.reference, "Source: "+data.source]
    .filter(Boolean).join("\n\n");
}
