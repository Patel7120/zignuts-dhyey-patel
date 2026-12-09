import clsx from "clsx";
import type { BudgetStatus } from "@/lib/types";

const FILL: Record<BudgetStatus, string> = {
  OK: "bg-emerald-500",
  WARNING: "bg-amber-500",
  OVER: "bg-rose-500",
};

/**
 * Budget bar. Track = 100% of cap with a tick at 90%. When over the cap the bar fills,
 * and the overflow portion is shown as a striped rose segment at the end.
 */
export function ProgressBar({
  ratio,
  status,
  size = "md",
  label,
}: {
  ratio: number;
  status: BudgetStatus;
  size?: "sm" | "md" | "lg";
  label?: string;
}) {
  const pct = Math.max(0, ratio) * 100;
  const over = pct > 100;
  // When over, scale so the cap sits at (100/pct) of the track.
  const capAt = over ? (100 / pct) * 100 : 100;
  const fill = over ? 100 : pct;
  const tickAt = over ? capAt * 0.9 : 90;
  const h = size === "sm" ? "h-1.5" : size === "lg" ? "h-3" : "h-2";

  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
      aria-label={label ?? "Budget used"}
      className={clsx("relative w-full overflow-hidden rounded-full bg-zinc-100", h)}
    >
      <div
        className={clsx("absolute inset-y-0 left-0 rounded-full motion-safe:transition-[width] motion-safe:duration-500", FILL[status])}
        style={{ width: `${over ? capAt : fill}%` }}
      />
      {over && (
        <div
          className="absolute inset-y-0 right-0 rounded-r-full bg-rose-500 motion-safe:transition-[width] motion-safe:duration-500"
          style={{
            width: `${100 - capAt}%`,
            backgroundImage:
              "repeating-linear-gradient(135deg, rgba(255,255,255,0.35) 0 4px, transparent 4px 8px)",
          }}
        />
      )}
      <div className="absolute inset-y-0 w-px bg-zinc-900/25" style={{ left: `${tickAt}%` }} aria-hidden />
      {over && <div className="absolute inset-y-0 w-0.5 bg-white" style={{ left: `${capAt}%` }} aria-hidden />}
    </div>
  );
}
