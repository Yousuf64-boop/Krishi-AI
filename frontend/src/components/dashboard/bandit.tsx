import { Link } from "react-router-dom";
import { GitCompareArrows } from "lucide-react";

export type Decision = {
  crop: string;
  policy: string;
  version: string;
  original_rank: number;
  candidates: number;
  values: number[];
};
type Metric = { accuracy: number; macro_f1: number; correct: number };
type Trial = Metric & {
  n: number;
  changed: number;
  gained: number;
  lost: number;
  per_seed: Record<string, Metric>;
};
export type Experiment = { version: string; seed: number; studies: Record<string, Trial> };

const percent = (n: number) => (100 * n).toFixed(2) + "%";
const count = (n: number) => n.toLocaleString("en-US");

export function PolicyPick({
  decision,
  ranking,
}: {
  decision?: Decision | null;
  ranking: { name: string; confidence: number }[];
}) {
  if (!decision) {
    return (
      <p className="text-xs text-muted-foreground">
        Experimental RL comparison unavailable. The soft vote is still available.
      </p>
    );
  }
  const same = decision.original_rank === 1;
  return (
    <section className="rounded-xl border bg-muted/40 p-3" aria-label="Reinforcement learning comparison">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="flex items-center gap-2 text-sm font-semibold">
          <GitCompareArrows className="h-4 w-4" aria-hidden /> Reinforcement learning
        </h4>
        <span className="rounded-full border bg-background px-2 py-0.5 text-xs">
          {same ? "Same first choice" : "Different first choice"}
        </span>
      </div>
      <dl className="my-3 grid grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-xs text-muted-foreground">Soft vote</dt>
          <dd className="font-semibold">{ranking[0].name}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">LinUCB · experimental</dt>
          <dd className="font-semibold">{decision.crop}</dd>
        </div>
      </dl>
      <p className="text-xs text-muted-foreground">
        {decision.candidates === 1
          ? "Only one crop had a positive score."
          : "LinUCB selected crop #" +
            decision.original_rank +
            " of " +
            decision.candidates +
            " from the soft vote list using the season and both models’ scores."}{" "}
        The percentages and SHAP explanations describe the soft vote.
      </p>
      <details className="mt-2 text-xs">
        <summary className="cursor-pointer font-medium text-primary">View policy scores</summary>
        <table className="my-2 w-full text-right tabular-nums">
          <thead>
            <tr>
              <th className="text-left">Crop</th>
              <th>Soft vote</th>
              <th>LinUCB</th>
            </tr>
          </thead>
          <tbody>
            {ranking.map((row, i) => (
              <tr
                key={row.name}
                className={
                  i + 1 === decision.original_rank ? "border-t bg-primary/10 font-bold" : "border-t"
                }
              >
                <td className="py-1 text-left">{row.name}</td>
                <td>{row.confidence.toFixed(2)}%</td>
                <td>{decision.values[i].toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-muted-foreground">
          The highest LinUCB score wins. Scores may be negative or exceed one. Compare them within this
          list only. Training used historical planted area, with no feedback from your account.
        </p>
      </details>
      <Link
        className="mt-2 inline-block text-xs font-semibold text-primary underline"
        to={decision.policy === "history" ? "/dashboard/research?study=history" : "/dashboard/research"}
      >
        Compare validation results
      </Link>
    </section>
  );
}

export function PolicyEvidence({ trial, vote, seed }: { trial: Trial; vote: Metric; seed: number }) {
  const delta = (100 * (trial.correct - vote.correct)) / trial.n;
  const runs = Object.values(trial.per_seed).map((s) => s.accuracy);
  return (
    <section className="my-4 rounded-xl border bg-muted/40 p-4 text-sm" aria-label="LinUCB experiment">
      <h4 className="font-semibold">Reinforcement learning · LinUCB</h4>
      <dl className="my-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
        {[
          ["Soft vote", percent(vote.accuracy)],
          ["LinUCB", percent(trial.correct / trial.n)],
          ["Difference", (delta > 0 ? "+" : "") + delta.toFixed(3) + " pp"],
        ].map(([name, value]) => (
          <div key={name}>
            <dt className="text-xs text-muted-foreground">{name}</dt>
            <dd className="text-lg font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p>
        LinUCB changed {count(trial.changed)} of {count(trial.n)} first choices. It corrected{" "}
        {count(trial.gained)} mistakes and replaced {count(trial.lost)} correct choices with errors.
      </p>
      <details className="mt-3">
        <summary className="cursor-pointer font-medium text-primary">How the RL experiment works</summary>
        <div className="mt-2 space-y-2 text-xs leading-relaxed text-muted-foreground">
          <p>
            This one-step contextual bandit chooses one of up to five candidates using the season, Random
            Forest and KNN scores, and whether their first choices agree.
          </p>
          <p>
            During offline training it explores candidates. Only its selected crop earns feedback, with 1
            for matching the recorded area leader and 0 otherwise. No yield or farmer feedback is
            available.
          </p>
          <p>
            Testing and user requests use fixed weights without exploration. We report seed {seed}. Across{" "}
            {runs.length} training orders, accuracy ranged from {percent(Math.min(...runs))} to{" "}
            {percent(Math.max(...runs))}. Differences are in percentage points (pp).
          </p>
        </div>
      </details>
    </section>
  );
}
