import type { Decision } from "./bandit";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "react-router-dom";
import { api, API_BASE_URL } from "@/services/api";
import { diseaseService } from "@/services/disease";
import { PanelCard } from "./primitives";
import { HistoryChart, type Trend } from "@/components/satellite/history";

type Crop = {
  name: string;
  confidence: number;
  forest: number;
  knn: number;
  years_leading: number;
  years_observed: number;
  shap: { base: number; effects: Record<string, number> };
};
type Field = { id: number; name: string; latitude: number; longitude: number };
type Market = { crop: string; price: number; market: string; date: string; variety: string };
type Snapshot = {
  point: { name: string; lat: number; lon: number };
  assembled: string;
  unavailable: Record<string, string>;
  soil?: { ph: number };
  satellite?: Trend;
  scan?: { date: string; condition: string | null; crop: string };
  weather?: { observed: string; temp: number; humidity: number; condition: string; rain: number };
  market?: Market[];
};
export type Ranking = {
  id: number;
  inputs: {
    train_count: number;
    bandit?: Decision | null;
    district: string;
    season: string;
    trees: number;
    neighbours: number;
    last_leader?: { year: number; crop: string };
    analysis?: Snapshot;
  };
  ranking: Crop[];
};
const selectStyle = "mt-1 w-full min-w-0 rounded-lg border bg-background p-2 text-sm";
export function ReportLink({ id }: { id: number }) {
  return (
    <a
      download
      href={API_BASE_URL + "/reports/" + id + ".pdf"}
      className="inline-flex shrink-0 items-center gap-2 rounded-lg border bg-background px-3 py-2 text-sm font-semibold text-primary hover:bg-muted"
    >
      <Download size={15} />
      Download PDF
    </a>
  );
}

export function FarmInputs({ disabled, centre }: { disabled: boolean; centre: number[] }) {
  const fields = useQuery({
    queryKey: ["farms"],
    queryFn: async () => (await api.get<Field[]>("/farms")).data,
  });
  const scans = useQuery({ queryKey: ["disease-history"], queryFn: diseaseService.history, retry: false });
  return (
    <fieldset disabled={disabled} className="min-w-0 space-y-3 rounded-xl bg-muted/50 p-3">
      <label className="block text-xs font-semibold">
        Observation point for farm analysis
        <select name="farm" className={selectStyle}>
          <option value="">District reference · {centre.join(", ")}</option>
          {fields.data?.map((f) => (
            <option value={f.id} key={f.id}>
              {f.name} · {f.latitude.toFixed(3)}, {f.longitude.toFixed(3)}
            </option>
          ))}
        </select>
      </label>
      {scans.data?.length > 0 && (
        <label className="block text-xs font-semibold">
          Attach a leaf screen
          <select name="scan" className={selectStyle}>
            <option value="">No scan</option>
            {scans.data.map((s) => (
              <option key={s.id} value={s.id}>
                {s.crop} · {s.condition || "Inconclusive"} · {s.created_at.slice(0, 10)} (#{s.id})
              </option>
            ))}
          </select>
        </label>
      )}
      {(fields.error || scans.error) && (
        <p className="text-xs text-destructive">Some saved fields or scans could not be loaded.</p>
      )}
      <p className="text-xs text-muted-foreground">
        Farm analysis sends the point to weather, soil and satellite services. Choose a{" "}
        <Link to="/dashboard/farms" className="underline">
          saved field
        </Link>{" "}
        in this district for local observations. District reference points can fall outside farmland. Rank
        crops uses only the regional model.
      </p>
    </fieldset>
  );
}

function Contribution({ crop }: { crop: Crop }) {
  const [expanded, expand] = useState(false);
  const sorted = Object.entries(crop.shap.effects).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const max = Math.max(0.01, Math.abs(sorted[0][1]));
  return (
    <div className="space-y-3">
      <h4 className="font-semibold">{crop.name}</h4>
      <p className="text-xs text-muted-foreground">
        Reference {crop.shap.base.toFixed(2)}% → model score {crop.confidence}%
      </p>
      {sorted.slice(0, expanded ? sorted.length : 5).map(([feature, value]) => (
        <div
          className="grid grid-cols-[minmax(6rem,1fr)_1.6fr_4rem] items-center gap-2 text-xs"
          key={feature}
        >
          <span>{feature}</span>
          <div className="relative h-3 rounded bg-muted">
            <span className="absolute left-1/2 h-full border-l border-foreground/40" />
            <span
              className={"absolute top-0.5 h-2 rounded " + (value >= 0 ? "bg-emerald-600" : "bg-amber-600")}
              style={{ [value >= 0 ? "left" : "right"]: "50%", width: (Math.abs(value) * 50) / max + "%" }}
            />
          </div>
          <span className="text-right tabular-nums">
            {value > 0 ? "+" : ""}
            {value.toFixed(2)} pp
          </span>
        </div>
      ))}
      <button
        type="button"
        className="text-xs font-semibold text-primary underline"
        onClick={() => expand(!expanded)}
      >
        {expanded ? "Show top five" : "Show all contributions"}
      </button>
    </div>
  );
}

export function AnalysisResults({ report: r }: { report: Ranking }) {
  const [left, setLeft] = useState(0),
    [right, setRight] = useState(1);
  const a = r.inputs.analysis;
  const choices = [left, right].slice(0, r.ranking.length);
  const pair = choices.map((i) => r.ranking[i]);
  const [marketCrop, filter] = useState("");
  const market = (a?.market || []).filter((x) => !marketCrop || x.crop === marketCrop);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-primary/5 p-4">
        <div>
          <h3 className="font-semibold">
            {r.inputs.district} · {r.inputs.season}
          </h3>
          <p className="text-xs text-muted-foreground">
            Saved analysis #{r.id} · {a ? "Regional ranking and field observations" : "Regional ranking"}
          </p>
        </div>
        <ReportLink id={r.id} />
      </div>
      {a && (
        <PanelCard
          title="Farm observations"
          subtitle={
            a.point.name +
            " · " +
            a.point.lat.toFixed(5) +
            ", " +
            a.point.lon.toFixed(5) +
            " · assembled " +
            new Date(a.assembled).toLocaleString()
          }
        >
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              [
                "OpenWeather",
                a.weather ? a.weather.temp + " °C · " + a.weather.condition : a.unavailable.weather,
                a.weather
                  ? a.weather.humidity +
                    "% humidity · " +
                    a.weather.rain +
                    "% rain chance next period · " +
                    new Date(a.weather.observed).toLocaleString()
                  : "",
              ],
              [
                "SoilGrids",
                a.soil ? "pH " + a.soil.ph : a.unavailable.soil,
                "Modelled surface soil · 0–5 cm",
              ],
              [
                "Sentinel-2",
                a.satellite
                  ? a.satellite.series.at(-1)!.ndvi.toFixed(3) + " NDVI"
                  : a.unavailable.satellite,
                "200 m sampling square",
              ],
              [
                "Leaf screening",
                a.scan ? a.scan.crop + " · " + (a.scan.condition || "Inconclusive") : "No scan selected",
                a.scan ? a.scan.date + " · Verify with a local expert" : "Optional",
              ],
            ].map(([label, value, detail]) => (
              <div key={label} className="rounded-xl bg-muted/60 p-4">
                <p className="text-xs text-muted-foreground">{label}</p>
                <p className="my-1 font-semibold">{value}</p>
                <p className="text-xs text-muted-foreground">{detail}</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted-foreground">
            Current observations are separate from historical seasonal inputs.{" "}
            <Link to="/dashboard/connections" className="underline">
              Check API connections
            </Link>
          </p>
          {a.satellite && <HistoryChart trend={a.satellite} />}
          <h4 className="mb-2 mt-5 font-semibold">State market sample · data.gov.in</h4>
          {a.market?.length ? (
            <>
              <select
                aria-label="Filter commodity"
                className={selectStyle}
                value={marketCrop}
                onChange={(e) => filter(e.target.value)}
              >
                <option value="">All commodities</option>
                {[...new Set(a.market.map((m) => m.crop))].sort().map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              {market.slice(0, 5).map((x, i) => (
                <div className="flex flex-wrap justify-between gap-2 border-b py-2 text-sm" key={i}>
                  <span>
                    {x.crop} · {x.market} · {x.date}
                  </span>
                  <strong>₹{x.price.toLocaleString("en-IN")} / quintal</strong>
                </div>
              ))}
              <p className="mt-2 text-xs text-muted-foreground">
                Showing {Math.min(5, market.length)} of {market.length} returned records. Check arrival
                dates.
              </p>
            </>
          ) : (
            <p className="text-sm">{a.unavailable.market}</p>
          )}
        </PanelCard>
      )}
      <PanelCard
        title="Compare ranked crops"
        subtitle="Choose two crops to compare their scores and historical frequency."
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[340px] table-fixed text-right text-sm tabular-nums">
            <thead>
              <tr>
                <th className="text-left">Measure</th>
                {choices.map((idx, i) => (
                  <th key={i} className="px-1 pb-3">
                    <select
                      aria-label={i ? "Second crop" : "First crop"}
                      className={selectStyle}
                      value={idx}
                      onChange={(e) => {
                        const k = Number(e.target.value);
                        if (i === 0) {
                          if (k === right) setRight(left);
                          setLeft(k);
                        } else {
                          if (k === left) setLeft(right);
                          setRight(k);
                        }
                      }}
                    >
                      {r.ranking.map((c, k) => (
                        <option key={c.name} value={k}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {["Combined score", "Random Forest", "KNN", "Years leading"].map((label, i) => (
                <tr className={"border-t " + (!i ? "bg-primary/10 font-semibold" : "")} key={label}>
                  <td className="p-2 text-left">{label}</td>
                  {pair.map((c) => (
                    <td key={c.name} className="p-2">
                      {
                        [
                          c.confidence + "%",
                          c.forest + "%",
                          c.knn + "%",
                          c.years_leading + " / " + c.years_observed,
                        ][i]
                      }
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {pair.length > 1 && (
          <p className="mt-3 text-sm">
            Score difference · {Math.abs(pair[0].confidence - pair[1].confidence).toFixed(2)} percentage
            points. Recorded years refer to {r.inputs.district} in {r.inputs.season}.
          </p>
        )}
      </PanelCard>
      <PanelCard
        title="What influenced the scores?"
        subtitle="Permutation SHAP · changes in percentage points (pp)"
      >
        <div className="grid gap-6 lg:grid-cols-2">
          {pair.map((c) => (
            <Contribution key={c.name} crop={c} />
          ))}
        </div>
        <p className="mt-4 text-xs text-muted-foreground">
          Green increases the score and amber decreases it relative to 24 training examples. Contributions
          are estimates for the combined model. They do not establish cause and effect.
        </p>
      </PanelCard>
    </div>
  );
}
