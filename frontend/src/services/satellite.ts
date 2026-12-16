import { api } from './api';
export type NDVIInterval = {from:string;to:string;ndvi:number;min:number;max:number;stdev:number;valid_pixels:number;sample_pixels:number;valid_percent:number};
export type SatelliteData = NDVIInterval & {series:NDVIInterval[];bounds:[number,number,number,number];radius_m:number;source:string;vegetation_status:string;change:number|null};
export const satelliteService = {async getByCoords(lat:number,lon:number,radius=100):Promise<SatelliteData>{return (await api.get<SatelliteData>('/satellite',{params:{lat,lon,radius},timeout:45000})).data;}};
