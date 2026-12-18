import { PolicyPick, PolicyEvidence, type Experiment } from "@/components/dashboard/bandit";
import {AnalysisResults, FarmInputs, type Ranking} from "@/components/dashboard/analysis";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Sprout } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { PanelCard } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import { api, API_BASE_URL } from "@/services/api";

type Manifest = {rows:number; districts:number; classes:number; start:number; end:number; states:number};
type Place = {centre:number[];key:string; state:string; district:string; seasons:string[]};
type Options = {locations:Place[]; ranges:Record<string,[number,number]>; manifest:Manifest};
type Profile = {features:Record<string,number>; history:{year:number; crop:string}[]};
type Score = {accuracy:number; macro_f1:number; correct:number};
type Test = {vote_top3_correct:number; without_history?:number; scores:Record<string,Score>; n:number; per_crop?:Record<string, Record<string,number>>};
export type RegionalStudy = {manifest:Manifest; bandit?:Experiment|null; validation:{trees:number; neighbours:number; studies:Record<string,Test>}};

const fields = [
  ["rainfall_mm","Seasonal rainfall (mm)"],["temp_mean_c","Mean temperature (°C)"],
  ["humidity_pct","Mean humidity (%)"],["soil_ph_h2o_0_30cm","Soil pH (0–30 cm)"]
];
const number = (n:number)=>n.toLocaleString("en-US");
const pct = (n:number)=>(100*n).toFixed(2)+"%";
const selectClass="mt-1 block w-full rounded-lg border bg-background p-2 text-sm";
const vote = "Soft vote";

function StudyHeader({data:m}:{data:Manifest}){
  return <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border bg-primary/5 p-4">
    <div>
      <p className="text-xl font-semibold">{number(m.rows)} district-season records</p>
      <p className="text-sm text-muted-foreground">India · {m.start}–{m.end} · {m.districts} districts · {m.classes} crop labels</p>
    </div>
    <a className="inline-flex items-center gap-2 rounded-lg border bg-card px-3 py-2 text-sm font-medium" href={API_BASE_URL+"/regional/data.csv"} download><Download size={16}/> Download CSV</a>
  </div>;
}

function Scenario({place,season,options}:{place:Place; season:string; options:Options}){
  const client=useQueryClient();
  const params={district:place.key,season};
  const [mode,setMode]=useState("geographic");
  const profile=useQuery({queryKey:["regional-profile",place.key,season],staleTime:Infinity,
    queryFn:async()=>(await api.get<Profile>("/regional/profile",{params})).data});
  const run=useMutation({mutationFn:async(payload:{features:Record<string,number>;analysis?:{farm:number|null;scan:number|null}})=>
    (await api.post<Ranking>("/regional/rank",{...params,mode,...payload},{timeout:85000})).data,
    onSuccess:()=>void client.invalidateQueries({queryKey:["history"]})});
  if(!profile.data) return <p role="status">{profile.error?.message||"Loading historical profile…"}</p>;
  const {features,history}=profile.data;
  const r=run.data;
  const last=history[history.length-1];
  const prior=r?.inputs.last_leader;
  return <><div className="grid items-start gap-4 lg:grid-cols-2">
    <PanelCard title="Seasonal conditions" subtitle={"Defaults are medians of "+history.length+" recorded years in "+place.district+". Adjust them to explore a scenario."}>
      <form className="space-y-4" onChange={()=>{if(!run.isPending) run.reset()}} onSubmit={event=>{
        event.preventDefault();
        const form=new FormData(event.currentTarget);
        const features=Object.fromEntries(fields.map(([k])=>[k,Number(form.get(k))]));
        const full=((event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement)?.value==="farm";
        const analysis={farm:Number(form.get("farm"))||null,scan:Number(form.get("scan"))||null};
        run.mutate(full?{features,analysis}:{features});
      }}>
        <div className="rounded-lg border p-3">
          <label className="text-sm font-medium">Ranking method
            <select className={selectClass} value={mode} disabled={run.isPending}
              onChange={e=>setMode(e.target.value)}>
              <option value="geographic">Geographic comparison</option>
              <option value="history">With crop history</option>
            </select>
          </label>
          <p className="mt-2 text-xs text-muted-foreground">
            {mode==="history"
              ? "Uses the last recorded area leader ("+last.crop+", "+last.year+") and local seasonal medians for a scenario beyond the archive. Records end in 2014."
              : "Uses district coordinates, season, soil and climate. All records from this district are excluded from training."}
          </p>
        </div>
        <div className="grid grid-cols-2 gap-3">{fields.map(([key,label])=>
          <label className="text-xs font-medium" key={key}>{label}
            <input required disabled={run.isPending} className={selectClass} type="number" step="any" name={key}
              defaultValue={features[key]} min={options.ranges[key][0]} max={options.ranges[key][1]}/>
          </label>)}</div>
        <p className="text-xs text-muted-foreground">SoilGrids estimates · Total N {features.soil_total_n_g_kg_0_30cm.toFixed(2)} g/kg · Clay {features.soil_clay_pct_0_30cm.toFixed(1)}% · Sand {features.soil_sand_pct_0_30cm.toFixed(1)}%</p>
        <div className="flex flex-wrap gap-2">
          <Button disabled={run.isPending} type="submit" variant="outline">Rank crops</Button>
          <Button type="reset" variant="outline" disabled={run.isPending} onClick={()=>run.reset()}>Reset medians</Button>
        </div>
        <FarmInputs disabled={run.isPending} centre={place.centre}/>
        <Button value="farm" className="w-full" disabled={run.isPending} type="submit"><Sprout size={16}/>{run.isPending?"Analysing…":"Analyse farm"}</Button>
        <p className="text-xs text-muted-foreground" role="status">{run.isPending?"Keep this page open. Satellite retrieval can take about a minute.":"Get crop comparison, SHAP explanations, field observations and a PDF. Results are saved in Farm Workspace."}</p>
        {run.error && <p role="alert" className="text-sm text-destructive">{run.error.message}</p>}
      </form>
    </PanelCard>
    <PanelCard title={r?"Crop ranking · "+r.inputs.district:"Historical leaders by area"}
      subtitle={r?number(r.inputs.train_count)+" training rows · "+(prior?"previous leader "+prior.crop+" ("+prior.year+")":"selected district excluded"):place.district+" · "+season+" · reported crop years"}>
      {r ? <div className="space-y-3" aria-live="polite">
        {r.ranking.map(x=><div key={x.name}>
          <div className="flex justify-between text-sm font-medium"><span>{x.name}</span><span>{x.confidence.toFixed(2)}%</span></div>
          <div className="my-1 h-2 overflow-hidden rounded bg-muted"><div className="h-full bg-primary" style={{width:x.confidence+"%"}}/></div>
          <p className="text-xs text-muted-foreground">Random Forest {x.forest}% · KNN {x.knn}%</p>
        </div>)}
        <div className="border-t pt-3 text-xs">The score averages two parts Random Forest ({r.inputs.trees} trees) and one part KNN ({r.inputs.neighbours} neighbours). It describes the model’s preference for an area leader, not the chance of a successful harvest.</div>
        <PolicyPick decision={r.inputs.bandit} ranking={r.ranking}/>
        <Button variant="outline" size="sm" onClick={()=>run.reset()}>View recorded crops</Button>
      </div> : <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">{history.slice().reverse().map(x=>
        <div className="rounded-lg bg-muted/60 px-3 py-2 text-sm" key={x.year}>
          <span className="block text-xs text-muted-foreground">{x.year}</span>{x.crop}
        </div>)}</div>}
    </PanelCard>
  </div>{r&&<AnalysisResults key={r.id} report={r}/>}</>;
}

export function RegionalPanel(){
  const [key,choose]=useState("");
  const [season,change]=useState("");
  const {data,error}=useQuery({queryKey:["regional-options"],staleTime:Infinity,
    queryFn:async()=>(await api.get<Options>("/regional/options")).data});
  if(!data) return <p role="status">{error?.message || "Loading districts…"}</p>;
  const {locations}=data;
  const place=locations.find(x=>x.key===key) || locations.find(x=>x.state==="West Bengal" && x.district==="Nadia") || locations[0];
  const selected=place.seasons.includes(season)?season:place.seasons[0];
  function pick(id:string){choose(id);change("")}
  return <div className="space-y-4">
    <StudyHeader data={data.manifest}/>
    <p className="text-sm">Explore which crop historically covered the most area under similar soil and weather conditions. Results describe regional planting patterns. Check local field suitability separately.</p>
    <div className="grid gap-3 sm:grid-cols-3">
      <label className="text-sm font-medium">State or territory<select className={selectClass} value={place.state} onChange={e=>pick(locations.find(x=>x.state===e.target.value)!.key)}>
        {[...new Set(locations.map(x=>x.state))].map(state=><option key={state}>{state}</option>)}
      </select></label>
      <label className="text-sm font-medium">District<select className={selectClass} value={place.key} onChange={e=>pick(e.target.value)}>
        {locations.filter(x=>x.state===place.state).map(x=><option value={x.key} key={x.key}>{x.district}</option>)}
      </select></label>
      <label className="text-sm font-medium">Season<select className={selectClass} value={selected} onChange={e=>change(e.target.value)}>
        {place.seasons.map(s=><option key={s}>{s}</option>)}
      </select></label>
    </div>
    <Scenario key={place.key+selected} place={place} season={selected} options={data}/>
    <p className="text-xs text-muted-foreground">Regional data adapted from <a className="underline" href="https://github.com/priyanshupriyank04/india-district-crop-dataset">priyanshupriyank04 (CC BY 4.0)</a> · Government of India crop area, ISRIC SoilGrids 2.0 and NASA POWER. Historical boundaries are approximate.</p>
    <Link className="inline-block text-sm font-semibold text-primary underline" to="/dashboard/research">Compare performance on unseen districts →</Link>
  </div>;
}

export function RegionalEvidence({data}:{data:RegionalStudy}){
  const tests=data.validation.studies;
  const [search]=useSearchParams();
  const [split,select]=useState(search.get("study")==="history"?"history":"district");
  const [crop,setCrop]=useState("Rice");
  const test=tests[split];
  const trial=data.bandit?.studies[split];
  const scores=trial?{...test.scores,"LinUCB (RL)":trial}:test.scores;
  const recalls=tests.district.per_crop!;
  const selected=recalls[crop];
  return <PanelCard title="Regional crop model" subtitle="The target is the largest reported planted area in a district, season and year.">
    <StudyHeader data={data.manifest}/>
    <p className="mt-4 text-sm font-medium">Random Forest ({data.validation.trees} trees) + KNN ({data.validation.neighbours} neighbours) · 2 to 1 soft vote</p>
    <div className="mt-3 grid gap-3 sm:grid-cols-2">
      {(["district","history"] as const).map(key=>
        <button key={key} className="rounded-xl border p-4 text-left hover:bg-muted/60" onClick={()=>select(key)}>
          <div className="text-xs font-semibold">{key==="district"?"Geographic comparison · unseen districts":"With crop history · 2012–2014"}</div>
          <div className="my-1 text-xl font-bold text-primary">{pct(tests[key].scores[vote].accuracy)}</div>
          <div className="text-xs text-muted-foreground">{key==="district"?"Entire districts held out from training":"Last-leader baseline "+pct(tests[key].scores["Repeat last leader"].accuracy)}</div>
        </button>)}
    </div>
    <div className="my-4 flex flex-wrap gap-2">
      {Object.entries({district:"Unseen districts",state:"Unseen states",year:"Later years",random:"Random rows",history:"With crop history"}).map(([key,label])=>
        <Button key={key} variant={split===key?"default":"outline"} size="sm" aria-pressed={split===key} onClick={()=>select(key)}>{label}</Button>)}
    </div>
    <p className="text-sm">{split==="history"?"Train through 2011 and score all 2012–2014 records using earlier leaders and medians only. For the "+test.without_history+" records without prior local history the ensemble uses training medians and the repeat rule uses the most common training crop.":
      split==="year"?"Geographic model trained through 2011 and tested on 2012–2014 with observed weather.":
      split==="random"?"The same districts can appear in both sets, making this test easier.": "Five folds keep each "+(split==="state"?"state or territory":"district")+" entirely in training or testing within each fold."}</p>
    <div className="my-4 divide-y text-sm sm:hidden">
      {Object.entries(scores).map(([name,score])=>
        <div key={name} className={"p-2 tabular-nums "+(name===vote?"bg-primary/10":"")}>
          <div className="flex justify-between gap-2 font-semibold"><span>{name}</span><span>{pct(score.accuracy)}</span></div>
          <p className="mt-1 text-xs text-muted-foreground">{number(score.correct)} / {number(test.n)} correct · Macro F1 {pct(score.macro_f1)}</p>
        </div>)}
    </div>
    <div className="my-3 hidden overflow-auto sm:block"><table className="w-full whitespace-nowrap text-right text-sm tabular-nums">
      <thead><tr>{["Model","Correct / tested","Accuracy","Macro F1"].map((t,i)=><th key={t} className={"p-2 "+(!i?"text-left":"")}>{t}</th>)}</tr></thead>
      <tbody>{Object.entries(scores).map(([name,r])=><tr className={"border-t "+(name===vote?"bg-primary/10":"")} key={name}>
        <td className="p-2 text-left">{name}</td><td className="p-2">{number(r.correct)} / {number(test.n)}</td><td className="p-2">{pct(r.accuracy)}</td><td className="p-2">{pct(r.macro_f1)}</td>
      </tr>)}</tbody>
    </table></div>
    {trial && <PolicyEvidence trial={trial} vote={test.scores[vote]} seed={data.bandit!.seed}/>}
    <p className="text-sm">The actual area leader was among the soft vote’s first three ranked crops in {pct(test.vote_top3_correct/test.n)} of cases. Accuracy above counts only first choices. Macro F1 gives every tested crop equal weight.</p>
    {split==="district"&&<>
    <p className="mt-3 text-sm">In the district test, {Object.values(recalls).filter(x=>x[vote]===0).length} of {Object.keys(recalls).length} crops had zero recall with soft voting. Check individual crops below.</p>
    <div className="mt-4 flex flex-wrap items-center gap-4 border-t pt-3 text-sm">
      <label>Unseen-district recall<select className={selectClass} value={crop} onChange={e=>setCrop(e.target.value)}>{Object.keys(recalls).sort().map(k=><option key={k}>{k}</option>)}</select></label>
      <p>Soft vote identified {pct(selected[vote])} of {number(selected.count)} actual {crop} records.</p>
    </div>
    </>}
    <Link className="mt-4 inline-block text-sm font-medium text-primary underline" to="/dashboard/crops">Explore a district →</Link>
  </PanelCard>;
}
