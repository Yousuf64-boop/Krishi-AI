import { api, ensureConfigured } from "./api";

export type SoilData = { ph:number; source:string };

export const soilService = {
  async getByCoords(lat: number, lon: number): Promise<SoilData> {
    ensureConfigured();
    const { data } = await api.get<SoilData>("/soil", { params: { lat, lon } });
    return data;
  },
};
