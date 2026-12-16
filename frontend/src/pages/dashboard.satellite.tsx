import {HistoryPanel} from "@/components/satellite/history";
import ScenePanel from '@/components/satellite/scene-panel';
import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {LineChart,Line,XAxis,YAxis,CartesianGrid,Tooltip,ResponsiveContainer} from 'recharts';
import {useLocationStore} from '@/stores/location-store';
import {satelliteService} from '@/services/satellite';
import {PageHeader,PanelCard} from '@/components/dashboard/primitives';
import {LocationPicker} from '@/components/location/location-picker';
import {FieldMap} from '@/components/satellite/field-map';
import {Button} from '@/components/ui/button';
export default function SatellitePanel(){
 const current=useLocationStore(s=>s.current); const [radius,setRadius]=useState(100);
 const {data,isFetching,error,refetch}=useQuery({queryKey:['satellite',current?.lat,current?.lon,radius],queryFn:()=>satelliteService.getByCoords(current!.lat,current!.lon,radius),enabled:false,staleTime:30*60_000,retry:false});
 return <div className="p-4 sm:p-8 space-y-4"><PageHeader title="Satellite intelligence" subtitle="Sentinel-2 surface reflectance • cloud-masked NDVI"/>

 <div className="grid lg:grid-cols-3 gap-4"><div className="lg:col-span-2"><PanelCard title="Sampling area" className="overflow-hidden"><div className="h-[400px]"><FieldMap bounds={data?.bounds}/></div><p className="text-xs text-muted-foreground mt-3">Select the field centre on the map. The square is a sampling area, not a surveyed field boundary.</p></PanelCard></div>
 <PanelCard title="Area & optional mosaics" subtitle="Use the keyless six-week history below. Copernicus credentials enable an optional weekly mosaic."><LocationPicker compact/><label className="block text-sm mt-4">Sampling half-width (metres)<select className="block border rounded-lg p-2 mt-2 bg-background w-full" value={radius} onChange={e=>setRadius(Number(e.target.value))}>{[50,100,200,500].map(v=><option key={v} value={v}>{v} m ({2*v} × {2*v} m)</option>)}</select></label><p className="text-xs text-muted-foreground mt-3">{current?`${current.lat.toFixed(5)}, ${current.lon.toFixed(5)}`:'Choose a location first.'}</p><Button className="mt-4 w-full" disabled={!current||isFetching} onClick={()=>void refetch()}>{isFetching?'Retrieving satellite observations…':'Get CDSE mosaics (optional)'}</Button></PanelCard></div>
 {error&&<div role="alert" className="rounded-xl border p-4 text-sm text-destructive">{(error as Error).message}</div>}
 {data&&<><div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[['Mean NDVI',data.ndvi.toFixed(3)],['Valid land pixels',`${data.valid_percent}%`],['Change since prior usable interval',data.change===null?'—':`${data.change>=0?'+':''}${data.change.toFixed(3)}`],['Latest interval',`${data.from.slice(0,10)} – ${data.to.slice(0,10)}`]].map(([label,value])=><div className="rounded-xl bg-card border p-4" key={label}><p className="text-xs text-muted-foreground">{label}</p><p className="text-lg font-bold mt-2">{value}</p></div>)}</div>
 <PanelCard title="Six-week vegetation trend"><div className="h-[280px]"><ResponsiveContainer width="100%" height="100%"><LineChart data={data.series.map(d=>({...d,date:d.from.slice(5,10)}))}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="date"/><YAxis domain={[-1,1]}/><Tooltip/><Line type="linear" dataKey="ndvi" stroke="#278455" strokeWidth={3} dot/></LineChart></ResponsiveContainer></div><p className="text-sm">{data.vegetation_status}. Pixel range: {data.min.toFixed(3)} to {data.max.toFixed(3)}; {data.valid_pixels} of {data.sample_pixels} usable pixels.</p><p className="text-xs text-muted-foreground mt-2">{data.source}. Weekly mosaics, not instantaneous readings. Intervals with insufficient usable land pixels are omitted.</p></PanelCard></>}
 <HistoryPanel current={current} radius={radius}/>
 <ScenePanel current={current} radius={radius}/>
 <PanelCard title="Interpretation"><p className="text-sm text-muted-foreground">NDVI = (near-infrared − red) / (near-infrared + red). Cloud, shadow, water, snow and uncertain pixels are excluded. Low NDVI can indicate bare soil, harvest or sparse crops; it does not establish disease, moisture stress or yield. Compare the same sampling area and crop stage over time.</p></PanelCard></div>;
}
