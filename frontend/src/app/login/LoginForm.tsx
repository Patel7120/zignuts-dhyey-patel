"use client";

import { useState, type FormEvent } from "react";
import { useSearchParams } from "next/navigation";
import { CircleAlert, Eye, EyeOff, Lock, Mail } from "lucide-react";
import { ApiError, api, errorMessage } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";

const DEMO = [
  { label: "Admin", email: "admin@demo.io" },
  { label: "PM", email: "pm.a@demo.io" },
  { label: "Member", email: "member@demo.io" },
];
const DEMO_PASSWORD = "Passw0rd!";

export function LoginForm() {
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErr, setFieldErr] = useState<{ email?: string; password?: string }>({});

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const fe: typeof fieldErr = {};
    if (!email.trim()) fe.email = "Enter your email address";
    if (!password) fe.password = "Enter your password";
    setFieldErr(fe);
    setError(null);
    if (fe.email || fe.password) return;

    setLoading(true);
    try {
      await api.login({ email: email.trim(), password });
      // Full navigation so middleware sees the fresh cookie.
      window.location.assign(safeNext(params.get("next"), window.location.origin));
    } catch (err) {
      setLoading(false);
      if (err instanceof ApiError && err.status === 401) setError("Invalid email or password.");
      else if (err instanceof ApiError && err.status === 422) setError("Please enter a valid email address.");
      else setError(errorMessage(err));
    }
  }

  function fill(demoEmail: string) {
    setEmail(demoEmail);
    setPassword(DEMO_PASSWORD);
    setError(null);
    setFieldErr({});
  }

  return (
    <>
      <Card className="mt-8 p-6">
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm text-rose-800">
              <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
              {error}
            </div>
          )}
          <Input
            label="Email"
            type="email"
            autoComplete="email"
            autoFocus
            placeholder="you@company.com"
            leading={<Mail className="h-4 w-4" aria-hidden />}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldErr.email}
          />
          <div className="relative">
            <Input
              label="Password"
              type={show ? "text" : "password"}
              autoComplete="current-password"
              placeholder="••••••••"
              leading={<Lock className="h-4 w-4" aria-hidden />}
              className="!pr-11"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              error={fieldErr.password}
            />
            <button
              type="button"
              onClick={() => setShow((s) => !s)}
              aria-label={show ? "Hide password" : "Show password"}
              aria-pressed={show}
              className="absolute top-[30px] right-1.5 flex h-8 w-8 items-center justify-center rounded-md text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
            >
              {show ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
            </button>
          </div>
          <Button type="submit" size="lg" loading={loading} className="w-full">
            {loading ? "Signing in…" : "Sign in"}
          </Button>
        </form>
      </Card>

      <div className="mt-6">
        <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">Demo accounts</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {DEMO.map((d) => (
            <button
              key={d.email}
              type="button"
              onClick={() => fill(d.email)}
              className="group flex items-center gap-2 rounded-full border border-zinc-200 bg-white py-1 pr-3 pl-1 text-xs text-zinc-700 shadow-[0_1px_2px_rgba(16,24,40,0.04)] hover:border-indigo-200 hover:bg-indigo-50 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none motion-safe:transition-all motion-safe:duration-150"
            >
              <span className="rounded-full bg-zinc-100 px-2 py-0.5 font-medium text-zinc-600 group-hover:bg-indigo-100 group-hover:text-indigo-700">
                {d.label}
              </span>
              {d.email}
            </button>
          ))}
        </div>
        <p className="mt-2 text-xs text-zinc-400">Click to fill. Password for all demo accounts: {DEMO_PASSWORD}</p>
      </div>
    </>
  );
}
