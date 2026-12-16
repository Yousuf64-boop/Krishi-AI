import { KrishiBot } from "@/components/chatbot/krishibot";
import { Outlet, Navigate, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { DashboardTopbar } from "@/components/dashboard/topbar";
import { DashboardSidebar, MobileBottomNav } from "@/components/dashboard/sidebar";
import { authService } from "@/services/auth";
export default function DashboardLayout(){
 const session=useQuery({queryKey:["session"],queryFn:authService.me,retry:false,staleTime:0,refetchOnMount:"always"});
 if(session.isPending) return <div className="p-12 text-center">Checking your session…</div>;
 if(session.isError){if(session.error.message.includes("Sign in required"))return <Navigate to="/auth/login" replace/>;return <div className="p-12 text-center">{session.error.message} <button className="underline" onClick={()=>session.refetch()}>Retry</button> · <Link to="/auth/login">Sign in</Link></div>;}
 return <div className="min-h-dvh bg-background"><DashboardTopbar/><div className="mx-auto flex max-w-[1600px]"><DashboardSidebar/><main className="min-w-0 flex-1 pb-24 lg:pb-8"><Outlet/></main></div><MobileBottomNav/><KrishiBot/></div>;
}
