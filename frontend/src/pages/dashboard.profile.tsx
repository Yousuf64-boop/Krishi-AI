import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { PageHeader, PanelCard } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/services/api";
import { authService } from "@/services/auth";
import { useLocationStore } from "@/stores/location-store";
import { toast } from "sonner";
export default function ProfilePanel(){
 const user=authService.getUser(); const [name,setName]=useState(user?.name||"");const [phone,setPhone]=useState(user?.phone||"");const [busy,setBusy]=useState(false);const nav=useNavigate();const qc=useQueryClient();
 const [oldPassword,setOldPassword]=useState('');const [newPassword,setNewPassword]=useState('');const [confirmPassword,setConfirmPassword]=useState('');
 async function changePassword(e:React.FormEvent){e.preventDefault();if(newPassword!==confirmPassword){toast.error('Passwords do not match');return;}setBusy(true);try{await api.post('/auth/password',{current_password:oldPassword,new_password:newPassword});setOldPassword('');setNewPassword('');setConfirmPassword('');toast.success('Password changed');}catch(e){toast.error((e as Error).message);}finally{setBusy(false);}}
 async function save(e:React.FormEvent){e.preventDefault();setBusy(true);try{await authService.update(name,phone);await qc.invalidateQueries({queryKey:["session"]});toast.success("Profile saved");}catch(e){toast.error((e as Error).message);}finally{setBusy(false);}}
 async function signOut(){try{await authService.logout();useLocationStore.setState({current:null,recents:[],favorites:[]});qc.clear();nav("/auth/login");}catch(e){toast.error((e as Error).message);}}
 return <div className="p-4 sm:p-8"><PageHeader title="Your profile" subtitle="Account details are stored securely on the server."/><PanelCard title="Personal details" className="max-w-xl"><form className="space-y-4" onSubmit={save}><label className="block">Name<Input required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label><label className="block">Phone<Input maxLength={30} value={phone} onChange={e=>setPhone(e.target.value)}/></label><label className="block">Email<Input disabled value={user?.email||""}/></label><Button disabled={busy}>Save changes</Button> <Button type="button" variant="outline" onClick={signOut}>Sign out</Button></form></PanelCard><PanelCard title="Change password" className="max-w-xl mt-4"><form className="space-y-4" onSubmit={changePassword}><label className="block">Current password<Input type="password" autoComplete="current-password" required maxLength={256} value={oldPassword} onChange={e=>setOldPassword(e.target.value)}/></label><label className="block">New password<Input type="password" autoComplete="new-password" required minLength={10} maxLength={256} value={newPassword} onChange={e=>setNewPassword(e.target.value)}/></label><label className="block">Confirm password<Input type="password" autoComplete="new-password" required minLength={10} maxLength={256} value={confirmPassword} onChange={e=>setConfirmPassword(e.target.value)}/></label><Button disabled={busy}>Update password</Button></form></PanelCard></div>;
}
