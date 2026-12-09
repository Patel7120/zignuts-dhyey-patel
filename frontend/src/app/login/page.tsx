import type { Metadata } from "next";
import { Suspense } from "react";
import { BarChart3, ShieldCheck, Sparkles } from "lucide-react";
import { Logo } from "@/components/shell/Logo";
import { LoginForm } from "./LoginForm";

export const metadata: Metadata = { title: "Sign in" };

const FEATURES = [
  { icon: BarChart3, title: "Budgets at a glance", text: "Monthly caps with live status: on track, near cap, over." },
  { icon: ShieldCheck, title: "Role-based access", text: "Everyone sees exactly the projects they work on." },
  { icon: Sparkles, title: "AI assistant", text: "Ask about hours and teams in plain English." },
];

export default function LoginPage() {
  return (
    <div className="flex min-h-screen bg-white">
      <aside className="relative hidden w-[46%] max-w-2xl overflow-hidden bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-700 p-12 text-white lg:flex lg:flex-col">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.12]"
          style={{
            backgroundImage:
              "linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)",
            backgroundSize: "40px 40px",
            maskImage: "radial-gradient(ellipse at top left, black 30%, transparent 75%)",
          }}
        />
        <div aria-hidden className="pointer-events-none absolute -right-32 -bottom-32 h-96 w-96 rounded-full bg-violet-400/30 blur-3xl" />
        <div className="relative">
          <Logo inverted />
        </div>
        <div className="relative mt-auto mb-auto max-w-md">
          <h2 className="text-4xl leading-tight font-semibold tracking-tight">
            Every hour accounted for. Every budget in view.
          </h2>
          <p className="mt-4 text-base text-indigo-100/90">
            Log time, keep projects under their monthly cap, and get answers without digging through spreadsheets.
          </p>
          <ul className="mt-10 space-y-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-4">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/20">
                  <f.icon className="h-4 w-4" aria-hidden />
                </span>
                <div>
                  <p className="text-sm font-medium">{f.title}</p>
                  <p className="text-sm text-indigo-100/80">{f.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-indigo-200/70">Internal tool · Demo environment</p>
      </aside>

      <main className="flex flex-1 items-center justify-center bg-zinc-50 px-5 py-12 sm:px-8">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">Welcome back</h1>
          <p className="mt-1 text-sm text-zinc-500">Sign in to your TimeTrack workspace.</p>
          <Suspense fallback={<div className="mt-8 h-72 rounded-2xl border border-zinc-200/80 bg-white" />}>
            <LoginForm />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
