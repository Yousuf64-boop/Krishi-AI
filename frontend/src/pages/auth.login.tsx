import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { toast } from "sonner";
import { authService } from "@/services/auth";
import { isApiConfigured } from "@/services/api";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(10, "At least 10 characters"),
  remember: z.boolean().optional(),
});

type FormValues = z.infer<typeof schema>;

function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: FormValues) => {
    try { await authService.login(v.email, v.password); queryClient.clear(); void navigate("/dashboard"); } catch(e) { toast.error((e as Error).message); }
  };

  return (
    <div>
      <h1 className="font-display text-3xl font-bold">{t("auth.login_title")}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{t("auth.login_sub")}</p>

      {!isApiConfigured && (
        <div className="mt-4 rounded-xl border border-warning/40 bg-warning/10 p-3 text-xs text-warning-foreground">
          ⚠️ Running in demo mode. Set <code className="font-mono">VITE_API_BASE_URL</code> in your{" "}
          <code className="font-mono">.env</code> for live authentication.
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="mt-8 space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="email">{t("auth.email")}</Label>
          <Input id="email" type="email" autoComplete="email" {...register("email")} />
          {errors.email && <p className="text-xs text-destructive">{errors.email.message}</p>}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">{t("auth.password")}</Label>
          <Input id="password" type="password" autoComplete="current-password" {...register("password")} />
          {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
        </div>
        <Button
          type="submit"
          disabled={isSubmitting}
          className="h-11 w-full rounded-full gradient-primary text-primary-foreground"
        >
          {isSubmitting ? "…" : t("auth.sign_in")}
        </Button>
      </form>


    </div>
  );
}

export default LoginPage;
