import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api";
import { Button } from "@/components/ui/button";
import { PanelCard } from "@/components/dashboard/primitives";
import type { LocationData } from "@/stores/location-store";

type Scene = {
  grid:(number|null)[][]; lat:number; lon:number; radius_m:number;
  ndvi:number; min:number; max:number; timestamp:string; scene:string;
  source:string; valid_pixels:number; sample_pixels:number; valid_percent:number;
};
type Selection = {sample:boolean; older:boolean; lat?:number; lon?:number; radius?:number};
const colors = ["#92400e","#e1a855","#e7dc87","#9cc768","#3b9156","#105338"];
const thresholds = [0,0.2,0.4,0.6,0.8];
function color(n:number|null){
  if (n===null) return "#94a3b8";
  const i = thresholds.findIndex(t=>n<t);
  return colors[i<0?5:i];
}

function SceneMap({scene:s}:{scene:Scene}){
  return <div className="mt-4 grid items-center gap-5 md:grid-cols-2">
    <div>
      <svg className="mx-auto w-full max-w-sm rounded-lg" role="img" aria-label="NDVI grid, north at top. Grey cells are excluded."
        viewBox={"0 0 "+s.grid.length+" "+s.grid.length} shapeRendering="crispEdges">
        {s.grid.map((row,y)=>row.map((v,x)=><rect key={y+"-"+x} x={x} y={y} width="1" height="1" fill={color(v)}><title>{v===null?"Masked":"NDVI "+v.toFixed(3)}</title></rect>))}
      </svg>
      <div className="mt-3 flex flex-wrap justify-center gap-2 text-xs">{["<0","0–.2",".2–.4",".4–.6",".6–.8","≥.8","Masked"].map((label,i)=><span key={label}><i className="mr-1 inline-block h-3 w-3 rounded-sm" style={{background:colors[i]||"#94a3b8"}}/>{label}</span>)}</div>
    </div>
    <div className="space-y-3 text-sm">
      <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Mean NDVI · {s.timestamp.slice(0,10)} UTC</p>
      <p className="text-4xl font-bold tabular-nums">{s.ndvi.toFixed(3)}</p>
      <p>Range {s.min.toFixed(3)} to {s.max.toFixed(3)} · {s.valid_pixels} of {s.sample_pixels} land samples retained ({s.valid_percent}%)</p>
      <p>{s.lat.toFixed(5)}, {s.lon.toFixed(5)} · {2*s.radius_m} m square · grid north up</p>
      <p className="break-all text-xs text-muted-foreground">{s.source}<br/>{s.scene}</p>
      <p className="text-xs text-muted-foreground">Contains modified Copernicus Sentinel data ({s.timestamp.slice(0,4)}). Red and near-infrared at 10 m, land mask at 20 m. A greener pixel alone cannot establish crop health.</p>
    </div>
  </div>;
}

export default function ScenePanel({current,radius}:{current:LocationData|null;radius:number}){
  const [choice,set] = useState<Selection>({sample:true,older:false});
  const q = useQuery({queryKey:["scene",choice],queryFn:async({signal})=>(await api.get<Scene>("/satellite/scene",{
    signal,timeout:55000,params:{...choice,sample:Number(choice.sample),older:Number(choice.older)}
  })).data,retry:false,staleTime:3600000,refetchOnWindowFocus:false});
  const changed = !choice.sample && (choice.lat!==current?.lat || choice.lon!==current?.lon || choice.radius!==radius);
  const run = () => {
    if(!current) return;
    if(!changed && !choice.sample && !choice.older) void q.refetch();
    else set({lat:current.lat,lon:current.lon,radius,sample:false,older:false});
  };
  return <PanelCard title={choice.sample?"Saved West Bengal example":"Selected Sentinel-2 scene"}
    subtitle={choice.sample?"Archived scene pair for the same site. Independent of your map selection.":"Latest indexed dates for the retrieved area. Results may be cached for one hour."}>
    <div className="flex flex-wrap gap-2">
      <Button disabled={!current || q.isFetching} onClick={run}>Retrieve selected area</Button>
      <Button variant="outline" disabled={q.isFetching} onClick={()=>set({...choice,older:!choice.older})}>{choice.older?"Latest acquisition":"Previous acquisition"}</Button>
      {!choice.sample && <Button variant="ghost" onClick={()=>set({sample:true,older:false})}>Saved example</Button>}
    </div>
    {(!current||changed)&&<p className="mt-3 text-sm">{changed?"Selection changed. Results below belong to the previous request. ":""}Set a centre on the map below, then retrieve the selected area.</p>}
    {q.isFetching && <p role="status" className="mt-3">Reading the scene and masking clouds…</p>}
    {q.error && <p role="alert" className="mt-3 text-destructive">{q.error.message}</p>}
    {q.data && <SceneMap scene={q.data}/>}
  </PanelCard>
}
