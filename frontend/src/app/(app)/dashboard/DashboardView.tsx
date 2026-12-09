"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import clsx from "clsx";
import { ChevronRight, CircleAlert, Clock, FolderKanban, FolderPlus, Plus, Sparkles, TriangleAlert } from "lucide-react";
import { api } from "@/lib/api";
import { can } from "@/lib/permissions";
import { currentMonth, formatMonth } from "@/lib/dates";
import { formatHours, formatHoursNumber, formatPct } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import type { ProjectSummary, UserOut } from "@/lib/types";
import { useSession } from "@/components/shell/SessionContext";
import { PageHeader } from "@/components/shell/PageHeader";
import { Button, buttonClasses } from "@/components/ui/Button";
import { StatCard } from "@/components/ui/StatCard";
import { StatusPill } from "@/components/ui/Badge";
import { ErrorAlert } from "@/components/ui/Alert";
import { EmptyState } from "@/components/ui/EmptyState";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { ProjectCard, ProjectCardSkeleton } from "@/components/projects/ProjectCard";

const SEVERITY = { OVER: 0, WARNING: 1, OK: 2 } as const;

/** ProjectSummary has no members, so fetch each project's detail for the avatar stacks. */
function useMembers(projects: ProjectSummary[] | undefined) {
  const [members, setMembers] = useState<Record<string, UserOut[]>>({});
  const ids = projects?.map((p) => p.id).join(",") ?? "";
  useEffect(() => {
    if (!ids) return;
    const ctrl = new AbortController();
    for (const id of ids.split(",")) {
      api
        .project(id, ctrl.signal)
        .then((d) => setMembers((m) => ({ ...m, [id]: d.members })))
        .catch(() => {
          if (!ctrl.signal.aborted) setMembers((m) => ({ ...m, [id]: [] }));
        });
    }
    return () => ctrl.abort();
  }, [ids]);
  return members;
}

function NeedsAttention({ projects }: { projects: ProjectSummary[] }) {
  const flagged = projects
    .filter((p) => p.status !== "OK")
    .sort((a, b) => SEVERITY[a.status] - SEVERITY[b.status] || b.month_pct - a.month_pct);
  if (!flagged.length) return null;
  return (
    <section aria-labelledby="attention-title" className="mb-8">
      <div className="mb-3 flex items-center gap-2">
        <TriangleAlert className="h-4 w-4 text-amber-600" aria-hidden />
        <h2 id="attention-title" className="text-sm font-semibold text-zinc-900">
          Needs attention
        </h2>
        <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 tabular-nums">
          {flagged.length}
        </span>
      </div>
      <Card className="divide-y divide-zinc-100 overflow-hidden">
        {flagged.map((p) => {
          const diff = p.month_used_hours - p.monthly_hour_cap;
          return (
            <Link
              key={p.id}
              href={`/projects/${p.id}`}
              className="group flex items-center gap-4 px-5 py-3.5 hover:bg-zinc-50/80 focus-visible:bg-zinc-50 focus-visible:outline-none"
            >
              <span
                aria-hidden
                className={clsx("h-2 w-2 shrink-0 rounded-full", p.status === "OVER" ? "bg-rose-500" : "bg-amber-500")}
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-zinc-900">{p.name}</p>
                <p className="truncate text-xs text-zinc-500">{p.client_name}</p>
              </div>
              <p className="hidden text-sm text-zinc-600 tabular-nums sm:block">
                {formatHoursNumber(p.month_used_hours)} / {formatHours(p.monthly_hour_cap)}
                <span className="ml-2 text-zinc-400">{formatPct(p.month_pct)}</span>
              </p>
              <p
                className={clsx(
                  "hidden w-36 text-right text-xs font-medium md:block",
                  p.status === "OVER" ? "text-rose-600" : "text-amber-700",
                )}
              >
                {p.status === "OVER" ? `Over cap by ${formatHours(diff)}` : "Within 10% of cap"}
              </p>
              <StatusPill status={p.status} />
              <ChevronRight className="h-4 w-4 shrink-0 text-zinc-300 group-hover:text-zinc-500" aria-hidden />
            </Link>
          );
        })}
      </Card>
    </section>
  );
}

function DashboardSkeleton() {
  return (
    <>
      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Card key={i} className="p-5">
            <Skeleton className="h-3 w-20" />
            <Skeleton className="mt-4 h-8 w-16" />
            <Skeleton className="mt-2 h-3 w-24" />
          </Card>
        ))}
      </div>
      <Skeleton className="mb-3 h-4 w-32" />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <ProjectCardSkeleton key={i} />
        ))}
      </div>
    </>
  );
}

export function DashboardView() {
  const { me, openAssistant } = useSession();
  const projects = useLoad((signal) => api.projects(signal), "projects");
  const members = useMembers(projects.data);
  const canCreate = can(me, "project.create");
  const month = currentMonth();

  const stats = useMemo(() => {
    const list = projects.data ?? [];
    return {
      count: list.length,
      hours: list.reduce((s, p) => s + p.month_used_hours, 0),
      cap: list.reduce((s, p) => s + p.monthly_hour_cap, 0),
      near: list.filter((p) => p.status === "WARNING").length,
      over: list.filter((p) => p.status === "OVER").length,
    };
  }, [projects.data]);

  const newProject = canCreate ? (
    <Link href="/projects/new" className={buttonClasses("primary")}>
      <Plus className="h-4 w-4" aria-hidden />
      New project
    </Link>
  ) : null;

  return (
    <>
      <PageHeader
        title={`Good to see you, ${me.name.split(" ")[0]}`}
        subtitle={
          <>
            {formatMonth(month)} ·{" "}
            {can(me, "project.view_all") ? "All projects in the workspace" : "Projects you create, manage or work on"}
          </>
        }
        actions={
          <>
            {can(me, "assistant.ask") && (
              <Button variant="secondary" onClick={openAssistant}>
                <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden />
                Ask AI
              </Button>
            )}
            {newProject}
          </>
        }
      />

      {projects.error && !projects.data ? (
        <ErrorAlert title="Couldn't load projects" message={projects.error} onRetry={projects.reload} />
      ) : !projects.data ? (
        <DashboardSkeleton />
      ) : projects.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={FolderKanban}
            title="No projects yet"
            description={
              canCreate
                ? "Create your first project to start tracking hours against a monthly cap."
                : "You haven't been added to any projects yet. Ask a project manager to add you."
            }
            action={
              canCreate ? (
                <Link href="/projects/new" className={buttonClasses("primary")}>
                  <FolderPlus className="h-4 w-4" aria-hidden />
                  Create a project
                </Link>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <>
          <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Projects" value={stats.count} icon={FolderKanban} hint="Visible to you" />
            <StatCard
              label="Hours this month"
              value={formatHoursNumber(stats.hours)}
              icon={Clock}
              hint={`of ${formatHours(stats.cap)} total cap`}
            />
            <StatCard
              label="Near cap"
              value={stats.near}
              icon={TriangleAlert}
              tone={stats.near > 0 ? "amber" : "neutral"}
              hint="Within 10% of cap"
            />
            <StatCard
              label="Over cap"
              value={stats.over}
              icon={CircleAlert}
              tone={stats.over > 0 ? "rose" : "neutral"}
              hint="Past the monthly cap"
            />
          </div>

          <NeedsAttention projects={projects.data} />

          <section aria-labelledby="projects-title">
            <div className="mb-3 flex items-center gap-2">
              <h2 id="projects-title" className="text-sm font-semibold text-zinc-900">
                All projects
              </h2>
              <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 tabular-nums">
                {projects.data.length}
              </span>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {projects.data.map((p) => (
                <ProjectCard key={p.id} project={p} members={members[p.id]} />
              ))}
            </div>
          </section>
        </>
      )}
    </>
  );
}
