import {api} from "./api";
export type MarketPrice={crop:string;market:string;state:string;date:string;price:number;variety:string};
export const marketService={async list(state?:string){return (await api.get<MarketPrice[]>("/market/prices",{params:state?{state}:undefined})).data;}};
