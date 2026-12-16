import { api } from "./api";
import { useLocationStore } from "@/stores/location-store";
export type AuthUser = {id:string; name:string; email:string; phone:string};
export type AuthResponse = {user:AuthUser};
function store(data:AuthResponse){let previous:string|null=null;try{previous=JSON.parse(localStorage.getItem("krishiai-user")||"null")?.id??null;}catch{}if(previous&&previous!==data.user.id)useLocationStore.setState({current:null,recents:[],favorites:[]});localStorage.setItem("krishiai-user",JSON.stringify(data.user));return data;}
export const authService = {
 async login(email:string,password:string){await api.get("/auth/csrf");return store((await api.post<AuthResponse>("/auth/login",{email,password})).data);},
 async register(input:{name:string;phone:string;email:string;password:string}){await api.get("/auth/csrf");return store((await api.post<AuthResponse>("/auth/register",input)).data);},
 async me(){await api.get("/auth/csrf");return store((await api.get<AuthResponse>("/auth/me")).data);},
 async update(name:string,phone:string){return store((await api.post<AuthResponse>("/auth/me",{name,phone})).data);},
 async logout(){await api.post("/auth/logout");localStorage.removeItem("krishiai-user");localStorage.removeItem("krishiai-location");localStorage.removeItem("krishiai-token");},
 getUser():AuthUser|null {try{return JSON.parse(localStorage.getItem("krishiai-user") || "null");}catch{return null;}},
 isAuthenticated(){return !!this.getUser();}
};
