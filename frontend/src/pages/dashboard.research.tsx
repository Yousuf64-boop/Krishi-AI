import {RegionalEvidence, type RegionalStudy} from "./regional";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { PageHeader, PanelCard } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import { api } from "@/services/api";

type Score = {accuracy:number; macro_f1:number};
type Run = {
  model:string; accuracy_mean:number; accuracy_std:number; macro_f1_mean:number;
  fold_accuracy:number[]; wet_tail:Score; holdout:Score & {
    errors:{actual:string; predicted:string}[]; correct:number; total:number
  }
};
type Study = {
  regional:RegionalStudy;
  leaves:{matrix:Record<string,Record<string,number>>;source:string;unsupported:string};

  benchmark:{results:Run[]; dataset_rows:number; classes:number; shuffled_training_accuracy:number; sha256:string};
  district:{raw_rows:number; train_rows:number; test_rows:number; unseen_groups_excluded:number;
    scores:Record<string,Score>; source:string; west_bengal:Record<string,Record<string,[number,string,number][]>>}
};
const pct = (value:number) => (value*100).toFixed(2)+"%";
const count = (value:number) => value.toLocaleString("en-US");

export default function Research(){
  const [index, select] = useState(0);
  const [district, choose] = useState("Bardhaman");
  const [season, change] = useState("");
  const query = useQuery({queryKey:["research"], queryFn:async()=>(await api.get<Study>("/research")).data});
  if (!query.data) return <p className="p-8" role="status">{query.error?.message || "Loading experiment results…"}</p>;
  const {benchmark:b, district:d, leaves:l} = query.data;
  const focus = b.results[index];
  const records = d.west_bengal[district];
  const seasons = Object.keys(records);
  const years = records[season || seasons[0]];
  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(query.data,null,2)],{type:"application/json"}));
    const a = document.createElement("a"); a.href=url; a.download="krishiai-evidence.json"; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  return <div className="space-y-5 p-4 sm:p-8">
    <PageHeader title="Model evidence" subtitle="Crop rankings, leaf screening and district history use separate datasets."
      actions={<Button onClick={save} variant="outline">Export results</Button>}/>
    <RegionalEvidence data={query.data.regional}/>
    <PanelCard title="NPK benchmark · which crop label matches the soil and climate?" subtitle={count(b.dataset_rows)+" observations · "+b.classes+" crops · 7 features · seed 42"}>
      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-right text-sm tabular-nums">
          <thead className="text-xs text-muted-foreground"><tr>{["Select a model","5-fold accuracy","Macro F1 (CV)","Random test","Wettest 20%"].map((t,i)=><th key={t} className={"p-3 "+(!i?"text-left":"")}>{t}</th>)}</tr></thead>
          <tbody>{b.results.map((r,i)=><tr key={r.model} className={"border-t "+(i===index?"bg-primary/10":"")}>
            <td className="p-3 text-left"><button className="font-medium underline underline-offset-4" aria-pressed={i===index} onClick={()=>select(i)}>{r.model}</button></td>
            {[r.accuracy_mean,r.macro_f1_mean,r.holdout.accuracy,r.wet_tail.accuracy].map((n,j)=><td key={j} className="p-3">{pct(n)}</td>)}
          </tr>)}</tbody>
        </table>
      </div>
      <p className="mt-4 text-sm">Each model uses the same folds. The random test reserves 20 examples per crop. The rainfall test retrains on the driest 80% of each crop and tests the wettest 20%. Both tests use the same underlying dataset.</p>
      <div className="mt-4 grid gap-5 rounded-xl bg-muted/60 p-4 md:grid-cols-2">
        <div><h3 className="font-semibold">{focus.model}</h3>
          <p className="my-2 text-sm">{focus.holdout.correct} / {focus.holdout.total} correct on the random test</p>
          <div className="flex flex-wrap gap-2">{focus.holdout.errors.map((e,i)=><span className="rounded-md border bg-card px-2 py-1 text-xs" key={i}>{e.actual} → {e.predicted}</span>)}</div>
        </div>
        <div><p className="mb-2 text-sm font-medium">Accuracy by validation fold</p>
          {focus.fold_accuracy.map((a,i)=><div key={i} className="flex items-center gap-3 text-xs tabular-nums">
            <span>Fold {i+1}</span><div className="h-2 flex-1 rounded bg-border"><div className="h-full rounded bg-primary" style={{width:pct(a)}}/></div>{pct(a)}
          </div>)}
          <p className="mt-2 text-xs">Standard deviation {(focus.accuracy_std*100).toFixed(2)} percentage points</p>
        </div>
      </div>
      <p className="my-4 text-sm text-muted-foreground">With shuffled training labels, Random Forest scored {pct(b.shuffled_training_accuracy)}. Uniform guessing would average {pct(1/b.classes)}. This check cannot rule out all leakage. Farm performance remains untested.</p>
      <Link className="text-sm font-semibold text-primary underline" to="/dashboard/crops">Open crop models →</Link>
    </PanelCard>
    <PanelCard title="Can the leaf model recognise an unfamiliar disease?" subtitle="Maize · PlantVillage subset · model outputs before the new display warning">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Object.entries(l.matrix).map(([label,row])=><div className={"rounded-xl border p-3 text-sm "+(label===l.unsupported?"border-amber-500 bg-amber-500/10":"")} key={label}>
          <p className="font-medium">{label}</p>
          <p className="my-2 text-lg font-bold">{row[label]||0} / {Object.values(row).reduce((a,b)=>a+b,0)} matched</p>
          {Object.entries(row).map(([name,n])=><p key={name} className="text-xs">{n} → {name}</p>)}
        </div>)}
      </div>
      <p className="my-3 text-sm">Northern leaf blight is outside the model’s classes. It assigned every example a different label, so the app withholds specific maize disease names. Training overlap is unknown. Controlled photos cannot establish field accuracy.</p>
      <a className="text-xs underline" href={l.source} target="_blank" rel="noreferrer">Source · PlantVillage subset, test split</a>
    </PanelCard>
    <PanelCard title="Earlier district study · location and season only" subtitle="India · district and season · historical study">
      <p className="text-sm">{count(d.raw_rows)} area records were grouped by district, year and season. After exclusions, {count(d.train_rows)} groups through 2011 trained the model. The test covers {count(d.test_rows)} groups in 2012–2014 with previous records. This measures crop prevalence, not the best crop to plant.</p>
      <div className="my-4 grid gap-3 sm:grid-cols-2">{Object.entries(d.scores).map(([name,r])=><div key={name} className="rounded-xl border p-4"><p className="text-sm">{name}</p><strong className="text-2xl">{pct(r.accuracy)}</strong> accuracy <p className="text-xs text-muted-foreground">Macro F1 {pct(r.macro_f1)}</p></div>)}</div>
      <p className="text-sm">Repeating the last recorded leader beat logistic regression. Neither method uses soil measurements or predicts yield.</p>
      <h3 className="mt-6 font-semibold">West Bengal archive</h3>
      <div className="my-3 flex flex-wrap gap-3">
        <select aria-label="District" className="rounded-lg border bg-background p-2" value={district} onChange={e=>{choose(e.target.value);change("")}}>{Object.keys(d.west_bengal).map(k=><option key={k}>{k}</option>)}</select>
        <select aria-label="Season" className="rounded-lg border bg-background p-2" value={season || seasons[0]} onChange={e=>change(e.target.value)}>{seasons.map(k=><option key={k}>{k}</option>)}</select>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">{years.map(([y,c,a])=><div key={y} className="rounded-lg bg-muted p-3 text-xs"><span>{y}</span><p className="my-1 font-semibold">{c}</p>{count(a)} ha</div>)}</div>
      <a className="mt-4 inline-block text-xs underline" href={d.source} target="_blank" rel="noreferrer">Source · Government of India, district-wise season-wise crop production statistics</a>
    </PanelCard>
  </div>
}
