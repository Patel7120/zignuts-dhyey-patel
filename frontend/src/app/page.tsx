"use client";

import { useEffect, useState } from "react";
import clsx from "clsx";
import { CircleCheck, CircleX, Clock, LoaderCircle } from "lucide-react";

type ApiState = "loading" | "ok" | "error";

// Placeholder page for the scaffold. The real UI arrives in Phase 5.
export default function Home() {
  const [api, setApi] = useState<ApiState>("loading");

  useEffect(() => {
    let cancelled = false;
    fetch("/api/health", { credentials: "include" })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((body: { status?: string }) => {
        if (!cancelled) setApi(body.status === "ok" ? "ok" : "error");
      })
      .catch(() => {
        if (!cancelled) setApi("error");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center gap-6 p-6">
      <div className="flex items-center gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white">
          <Clock className="h-5 w-5" aria-hidden />
        </span>
        <h1 className="text-2xl font-semibold tracking-tight">Time Tracker</h1>
      </div>

      <div
        className={clsx(
          "flex items-center gap-2 rounded-full border px-4 py-1.5 text-sm font-medium",
          api === "loading" && "border-slate-200 bg-white text-slate-600",
          api === "ok" && "border-emerald-200 bg-emerald-50 text-emerald-700",
          api === "error" && "border-red-200 bg-red-50 text-red-700",
        )}
        role="status"
      >
        {api === "loading" && <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />}
        {api === "ok" && <CircleCheck className="h-4 w-4" aria-hidden />}
        {api === "error" && <CircleX className="h-4 w-4" aria-hidden />}
        {api === "loading" && "Checking API…"}
        {api === "ok" && "API is up"}
        {api === "error" && "API unreachable"}
      </div>

      <p className="text-xs text-slate-500">
        Timezone: {process.env.NEXT_PUBLIC_APP_TIMEZONE ?? "UTC"}
      </p>
    </main>
  );
}
