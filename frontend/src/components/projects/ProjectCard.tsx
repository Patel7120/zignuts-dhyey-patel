import Link from "next/link";
import clsx from "clsx";
import { ArrowUpRight } from "lucide-react";
import type { ProjectSummary, UserOut } from "@/lib/types";
import { formatHours, formatHoursNumber, formatPct } from "@/lib/format";
import { Avatar, AvatarStack } from "@/components/ui/Avatar";
import { StatusPill } from "@/components/ui/Badge";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Skeleton } from "@/components/ui/Skeleton";
import { cardClasses } from "@/components/ui/Card";

export function ProjectCard({ project, members }: { project: ProjectSummary; members?: UserOut[] }) {
  const p = project;
  const left = p.monthly_hour_cap - p.month_used_hours;
  return (
    <Link
      href={`/projects/${p.id}`}
      className={clsx(
        cardClasses,
        "group flex flex-col p-5 hover:-translate-y-px hover:border-zinc-300/80 hover:shadow-md",
        "focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none",
        "motion-safe:transition-all motion-safe:duration-150",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="flex items-center gap-1 truncate text-[15px] font-semibold text-zinc-900">
            <span className="truncate">{p.name}</span>
            <ArrowUpRight
              className="h-4 w-4 shrink-0 text-zinc-300 opacity-0 group-hover:opacity-100 motion-safe:transition-opacity"
              aria-hidden
            />
          </h3>
          <p className="truncate text-sm text-zinc-500">{p.client_name}</p>
        </div>
        <StatusPill status={p.status} />
      </div>

      <div className="mt-6 flex items-baseline justify-between gap-2">
        <p className="tabular-nums">
          <span className="text-2xl font-semibold tracking-tight text-zinc-900">
            {formatHoursNumber(p.month_used_hours)}
          </span>
          <span className="text-sm text-zinc-400"> / {formatHours(p.monthly_hour_cap)}</span>
        </p>
        <span
          className={clsx(
            "text-sm font-medium tabular-nums",
            p.status === "OVER" ? "text-rose-600" : p.status === "WARNING" ? "text-amber-700" : "text-zinc-500",
          )}
        >
          {formatPct(p.month_pct)}
        </span>
      </div>
      <div className="mt-3">
        <ProgressBar ratio={p.month_pct} status={p.status} label={`${p.name} budget used`} />
      </div>
      <p
        className={clsx(
          "mt-2 text-xs tabular-nums",
          p.status === "OVER" ? "font-medium text-rose-600" : "text-zinc-500",
        )}
      >
        {left < 0 ? `Over by ${formatHours(-left)}` : `${formatHours(left)} left this month`}
      </p>

      <div className="mt-5 flex items-center justify-between gap-3 border-t border-zinc-100 pt-4">
        <div className="flex min-w-0 items-center gap-2">
          {p.manager ? (
            <>
              <Avatar name={p.manager.name} size="xs" />
              <span className="truncate text-xs text-zinc-600">
                {p.manager.name}
                <span className="text-zinc-400"> · Manager</span>
              </span>
            </>
          ) : (
            <span className="text-xs text-zinc-400">No manager</span>
          )}
        </div>
        {members === undefined ? (
          <Skeleton className="h-6 w-16 rounded-full" />
        ) : members.length > 0 ? (
          <AvatarStack names={members.map((m) => m.name)} size="xs" />
        ) : (
          <span className="text-xs text-zinc-400">No members</span>
        )}
      </div>
    </Link>
  );
}

export function ProjectCardSkeleton() {
  return (
    <div className={clsx(cardClasses, "p-5")}>
      <div className="flex justify-between">
        <div className="space-y-2">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-3 w-20" />
        </div>
        <Skeleton className="h-5 w-20 rounded-full" />
      </div>
      <Skeleton className="mt-6 h-7 w-36" />
      <Skeleton className="mt-3 h-2 w-full rounded-full" />
      <Skeleton className="mt-2 h-3 w-24" />
      <div className="mt-5 flex justify-between border-t border-zinc-100 pt-4">
        <Skeleton className="h-6 w-28" />
        <Skeleton className="h-6 w-16 rounded-full" />
      </div>
    </div>
  );
}
