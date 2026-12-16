import {useQuery} from "@tanstack/react-query";
import {useLocationStore} from "@/stores/location-store";
import {soilService} from "@/services/soil";
import {PageHeader,PanelCard} from "@/components/dashboard/primitives";
import {LocationPicker} from "@/components/location/location-picker";
import {Link} from "react-router-dom";
export default function SoilPanel(){const loc=useLocationStore(s=>s.current);const q=useQuery({queryKey:["soil",loc?.lat,loc?.lon],queryFn:()=>soilService.getByCoords(loc!.lat,loc!.lon),enabled:!!loc,retry:false});return <div className="p-4 sm:p-8"><PageHeader title="Soil intelligence" subtitle="Location-based soil pH estimate; use laboratory results for crop decisions."/><div className="grid gap-4 lg:grid-cols-3"><PanelCard title="SoilGrids pH" className="lg:col-span-2">{!loc?<p>Select your field location.</p>:q.isPending?<p>Loading estimate…</p>:q.isError?<p role="alert">{q.error.message}</p>:<><p className="font-display text-5xl text-primary font-bold">{q.data.ph}</p><p className="text-sm mt-2">{q.data.source}</p></>}<div className="mt-5 rounded-xl bg-muted p-4 text-sm">N, P, K, moisture and organic carbon are not inferred from coordinates. Enter measured NPK and pH in <Link to="/dashboard/crops" className="underline font-semibold">Crop Recommendation</Link>.</div></PanelCard><LocationPicker/></div></div>}
