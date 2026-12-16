import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { Button } from "@/components/ui/button";
import { PanelCard } from "@/components/dashboard/primitives";
import { api } from "@/services/api";
import type { LocationData } from "@/stores/location-store";

type Observation = {
  timestamp: string;
  ndvi: number;
  valid_percent: number;
  scene: string;
  lat: number;
  lon: number;
  radius_m: number;
};
export type Trend = {
  series: Observation[];
  from: string;
  to: string;
  masked: number;
  failed: number;
  empty: number;
  change: number | null;
  archived?: boolean;
};
export const getTrend = async (
  lat: number,
  lon: number,
  radius: number,
  sample = false,
  signal?: AbortSignal,
) =>
  (
    await api.get<Trend>("/satellite/history", {
      params: sample ? { sample: 1 } : { lat, lon, radius },
      timeout: 53000,
      signal,
    })
  ).data;

export function HistoryChart({ trend: t }: { trend: Trend }) {
  const last = t.series[t.series.length - 1];
  const day = 86400000;
  const start = Date.parse(t.from);
  const chart = Array.from({ length: 6 }, (_, i) => {
    const stamp = start + i * 7 * day;
    const row = t.series.find(
      (s) => Date.parse(s.timestamp) >= stamp && Date.parse(s.timestamp) < stamp + 7 * day,
    );
    return {
      date: row?.timestamp.slice(0, 10) || new Date(stamp).toISOString().slice(0, 10),
      ndvi: row?.ndvi ?? null,
    };
  });
  return (
    <div className="mt-4 space-y-3">
      <p className="text-xs font-medium text-muted-foreground">
        {t.archived ? "Saved West Bengal example" : "Earth Search · Sentinel-2"} · {last.lat.toFixed(4)},{" "}
        {last.lon.toFixed(4)} · {2 * last.radius_m} m square
      </p>
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-xl bg-primary/5 p-3">
          <div className="text-xs">Latest · {last.timestamp.slice(0, 10)}</div>
          <strong className="text-xl">{last.ndvi.toFixed(3)}</strong>
        </div>
        <div className="rounded-xl bg-muted p-3">
          <div className="text-xs">Change since prior observation</div>
          <strong className="text-xl">
            {t.change === null ? "—" : (t.change > 0 ? "+" : "") + t.change.toFixed(3)}
          </strong>
        </div>
      </div>
      <div className="h-52 min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chart} margin={{ left: -20, right: 18, top: 10, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="date" tickFormatter={(x) => x.slice(5)} fontSize={11} />
            <YAxis domain={[-1, 1]} fontSize={11} />
            <Tooltip contentStyle={{ background: "var(--card)", borderRadius: 10 }} />
            <Line
              isAnimationActive={false}
              dataKey="ndvi"
              name="NDVI"
              stroke="#299764"
              strokeWidth={3}
              dot={{ r: 4 }}
              connectNulls={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-muted-foreground">
        {t.from} to {t.to} UTC · {t.series.length} usable · {t.masked} masked · {t.empty} empty · {t.failed}{" "}
        unavailable. One acquisition per seven-day window. Missing weeks are gaps. Contains modified
        Copernicus Sentinel data.
      </p>
      <details>
        <summary className="cursor-pointer text-sm font-medium">
          Acquisitions and valid land coverage
        </summary>
        {t.series.map((s) => (
          <p key={s.scene} className="break-words border-b py-2 text-xs">
            {s.timestamp.slice(0, 10)} · {s.ndvi.toFixed(4)} NDVI · {s.valid_percent}% valid · {s.scene}
          </p>
        ))}
      </details>
    </div>
  );
}

export function HistoryPanel({ current, radius }: { current: LocationData | null; radius: number }) {
  const [sample, choose] = useState(true);
  const query = useQuery({
    queryKey: ["ndvi-history", sample, current?.lat, current?.lon, radius],
    queryFn: ({ signal }) => getTrend(current?.lat || 0, current?.lon || 0, radius, sample, signal),
    enabled: sample || !!current,
    staleTime: 3600000,
    retry: false,
    refetchOnWindowFocus: false,
  });
  return (
    <PanelCard title="Six weeks of Sentinel-2 NDVI" subtitle="Public imagery · no API key required">
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={!current || query.isFetching}
          onClick={() => (sample ? choose(false) : void query.refetch())}
        >
          Load selected area history
        </Button>
        {!sample && (
          <Button variant="outline" onClick={() => choose(true)}>
            Saved example
          </Button>
        )}
      </div>
      {!current && <p className="mt-3 text-sm">Choose a location on the map to analyse your area.</p>}
      {query.isFetching && (
        <p role="status" className="mt-4 text-sm">
          Reading red and near-infrared bands and filtering cloudy pixels…
        </p>
      )}
      {query.error && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {query.error.message}
        </p>
      )}
      {query.data && <HistoryChart trend={query.data} />}
    </PanelCard>
  );
}
