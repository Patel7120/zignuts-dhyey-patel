import type { ReactNode } from "react";
import clsx from "clsx";
import type { LucideIcon } from "lucide-react";
import { cardClasses } from "./Card";

type Tone = "neutral" | "amber" | "rose";

const TONE: Record<Tone, { card: string; icon: string; value: string }> = {
  neutral: { card: "", icon: "bg-indigo-50 text-indigo-600", value: "text-zinc-900" },
  amber: { card: "!border-amber-200 !bg-amber-50/60", icon: "bg-amber-100 text-amber-700", value: "text-amber-900" },
  rose: { card: "!border-rose-200 !bg-rose-50/60", icon: "bg-rose-100 text-rose-700", value: "text-rose-900" },
};

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon: LucideIcon;
  tone?: Tone;
}) {
  const t = TONE[tone];
  return (
    <div className={clsx(cardClasses, "p-5", t.card)}>
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">{label}</p>
        <span className={clsx("flex h-8 w-8 items-center justify-center rounded-lg", t.icon)}>
          <Icon className="h-4 w-4" aria-hidden />
        </span>
      </div>
      <p className={clsx("mt-3 text-3xl font-semibold tracking-tight tabular-nums", t.value)}>{value}</p>
      {hint && <p className="mt-1 text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}
