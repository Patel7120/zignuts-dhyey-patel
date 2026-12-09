import type { ReactNode } from "react";
import clsx from "clsx";
import { CircleAlert, CircleCheck, TriangleAlert } from "lucide-react";
import type { BudgetStatus } from "@/lib/types";

type Tone = "neutral" | "indigo" | "emerald" | "amber" | "rose";

const tones: Record<Tone, string> = {
  neutral: "bg-zinc-100 text-zinc-700 ring-zinc-200",
  indigo: "bg-indigo-50 text-indigo-700 ring-indigo-200/70",
  emerald: "bg-emerald-50 text-emerald-700 ring-emerald-200/70",
  amber: "bg-amber-50 text-amber-800 ring-amber-200/80",
  rose: "bg-rose-50 text-rose-700 ring-rose-200/70",
};

export function Badge({
  tone = "neutral",
  children,
  className,
  title,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={clsx(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

const STATUS: Record<BudgetStatus, { tone: Tone; label: string; Icon: typeof CircleCheck; hint: string }> = {
  OK: { tone: "emerald", label: "On track", Icon: CircleCheck, hint: "Under 90% of the monthly cap" },
  WARNING: { tone: "amber", label: "Near cap", Icon: TriangleAlert, hint: "Within 10% of cap" },
  OVER: { tone: "rose", label: "Over cap", Icon: CircleAlert, hint: "Over the monthly cap" },
};

/** Budget status with icon + text label, never colour alone. */
export function StatusPill({ status, className }: { status: BudgetStatus; className?: string }) {
  const s = STATUS[status];
  return (
    <Badge tone={s.tone} className={className} title={s.hint}>
      <s.Icon className="h-3.5 w-3.5" aria-hidden />
      {s.label}
    </Badge>
  );
}

/** One-line explanation of the status, e.g. "Over cap by 12 h". */
export function statusDetail(status: BudgetStatus, used: number, cap: number, fmt: (h: number) => string) {
  if (status === "OVER") return `Over cap by ${fmt(used - cap)}`;
  if (status === "WARNING") return "Within 10% of cap";
  return `${fmt(Math.max(cap - used, 0))} left`;
}
