import axios from "axios";
import { useLocationStore } from "@/stores/location-store";
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";
export const isApiConfigured = true;
export const api = axios.create({baseURL: API_BASE_URL, timeout: 25000, withCredentials: true, xsrfCookieName: "csrftoken", xsrfHeaderName: "X-CSRFToken"});
api.interceptors.response.use(r => r, e => {
  const status = e.response?.status;
  if (status === 401 && window.localStorage.getItem("krishiai-user")) {window.localStorage.removeItem("krishiai-user");useLocationStore.setState({current:null,recents:[],favorites:[]});}
  return Promise.reject(new Error(e.response?.data?.error || e.response?.data?.detail || (status === 403 ? "Access denied or session expired. Reload and sign in again." : status === 401 ? "Sign in required." : status === 429 ? "Too many requests. Please retry shortly." : e.response ? `Request failed (${status})` : "Cannot reach the server.")));
});
export class ApiNotConfiguredError extends Error {}
export const ensureConfigured = () => {};
