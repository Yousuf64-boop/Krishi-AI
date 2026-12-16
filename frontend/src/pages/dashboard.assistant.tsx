import Chat from "@/components/chatbot/chat";
import { PageHeader } from "@/components/dashboard/primitives";

export default function AssistantPanel() {
  return (
    <div className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="KrishiBot" subtitle="Farm records and live Gemini chat · English, বাংলা, हिन्दी" />
      <div className="flex h-[70dvh] min-h-[400px] flex-col overflow-hidden rounded-2xl border bg-card">
        <Chat />
      </div>
    </div>
  );
}
