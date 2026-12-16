import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/dashboard/primitives";
import { api } from "@/services/api";

const names: Record<string, [string, string]> = {
  gemini: ["Google Gemini", "Check model access · GEMINI_API_KEY"],
  satellite: ["Sentinel-2", "Search the public Earth Search catalogue"],
  weather: ["OpenWeather", "Current observations and forecast · OPENWEATHER_API_KEY"],
  soil: ["SoilGrids", "Check surface pH estimates"],
  market: ["Mandi prices", "DATA_GOV_API_KEY and DATA_GOV_RESOURCE_ID"],
  disease: ["Leaf model", "Load the local ONNX checkpoint"],
  cdse: ["Copernicus OAuth", "Optional weekly mosaics · CDSE_CLIENT_ID and CDSE_CLIENT_SECRET"],
};
type Check = { status: string; detail: string; checked?: string; ms?: number };
export default function Connections() {
  const { data, error } = useQuery({
    queryKey: ["connections"],
    queryFn: async () => (await api.get<Record<string, boolean>>("/connections")).data,
  });
  const [checks, update] = useState<Record<string, Check>>({});
  const running = Object.values(checks).some((r) => r.status === "checking");
  async function check(key: string) {
    const set = (v: Check) => update((prev) => ({ ...prev, [key]: v }));
    set({ status: "checking", detail: "Checking…" });
    try {
      set((await api.post<Check>("/connections", { service: key }, { timeout: 32000 })).data);
    } catch (e) {
      set({ status: "error", detail: (e as Error).message });
    }
  }
  const keys = Object.keys(names);
  return (
    <div className="space-y-5 p-4 sm:p-8">
      <PageHeader
        title="API connections"
        subtitle="Server configuration and service checks"
        actions={
          <Button
            disabled={!data || running}
            onClick={() => {
              for (const key of keys) if (data?.[key]) void check(key);
            }}
          >
            <RefreshCw size={16} />
            Check all
          </Button>
        }
      />
      <p className="rounded-xl border bg-muted/40 p-4 text-sm">
        Checks use a public West Bengal sample point and may use provider quota or cached results. Gemini
        checks model metadata without sending a prompt. A check does not verify all features of a service.
      </p>
      {error && <p role="alert">{error.message}</p>}
      {data && (
        <div className="grid gap-4 md:grid-cols-2">
          {keys.map((key) => {
            const result = checks[key];
            const state = !data[key]
              ? "Setup needed"
              : result?.status === "ok"
                ? "Connected"
                : result?.status === "error"
                  ? "Unavailable"
                  : result?.status === "checking"
                    ? "Checking"
                    : "Untested";
            return (
              <div className="space-y-3 rounded-2xl border bg-card p-5" key={key}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <strong>{names[key][0]}</strong>
                  <span
                    className={
                      "inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs " +
                      (state === "Connected"
                        ? "bg-primary/10 text-primary"
                        : state === "Unavailable"
                          ? "bg-destructive/10 text-destructive"
                          : "bg-muted")
                    }
                  >
                    <Activity size={12} />
                    {state}
                  </span>
                </div>
                <p className="break-words text-xs text-muted-foreground">{names[key][1]}</p>
                <p className="text-sm" aria-live="polite">
                  {result?.detail ||
                    (data[key]
                      ? "Ready to check"
                      : "Set credentials in the backend environment and restart.")}
                </p>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!data[key] || result?.status === "checking"}
                    onClick={() => void check(key)}
                  >
                    Check
                  </Button>
                  {result?.checked && (
                    <span className="text-xs text-muted-foreground">
                      {new Date(result.checked).toLocaleTimeString()} · {result.ms} ms
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
