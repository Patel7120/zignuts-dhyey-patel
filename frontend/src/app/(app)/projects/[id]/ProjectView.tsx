"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import clsx from "clsx";
import { ChevronLeft, ChevronRight, Clock, FolderSearch, Plus, Sparkles, UserPlus, UserRoundCog } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { budgetStatus } from "@/lib/budget";
import { can, canAddMember } from "@/lib/permissions";
import { currentMonth, formatDay, formatMonth, shiftMonth } from "@/lib/dates";
import { formatHours, formatHoursNumber, formatPct, ROLE_LABEL } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";
import type { ProjectDetail, TimeEntryOut, UserOut } from "@/lib/types";
import { useSession } from "@/components/shell/SessionContext";
import { PageHeader } from "@/components/shell/PageHeader";
import { Avatar } from "@/components/ui/Avatar";
import { Badge, StatusPill } from "@/components/ui/Badge";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/Alert";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Skeleton } from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { LogTimeSlideOver } from "@/components/projects/LogTimeSlideOver";
import { UserPickerModal } from "@/components/projects/UserPickerModal";

/* ---------- Budget ---------- */

function Figure({ label, value, tone }: { label: string; value: string; tone?: "rose" | "amber" }) {
  return (
    <div>
      <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">{label}</p>
      <p
        className={clsx(
          "mt-1 text-2xl font-semibold tracking-tight tabular-nums sm:text-3xl",
          tone === "rose" ? "text-rose-600" : tone === "amber" ? "text-amber-700" : "text-zinc-900",
        )}
      >
        {value}
      </p>
    </div>
  );
}

function BudgetCard({
  project,
  month,
  onMonth,
  entries,
  entriesLoading,
}: {
  project: ProjectDetail;
  month: string;
  onMonth: (m: string) => void;
  entries: TimeEntryOut[] | undefined;
  entriesLoading: boolean;
}) {
  const thisMonth = currentMonth();
  const isCurrent = month === thisMonth;
  const cap = project.monthly_hour_cap;

  // Current month: authoritative figures from the API. Past months: summed from the entries.
  let used: number | null = null;
  if (isCurrent) used = project.month_used_hours;
  else if (entries && !entriesLoading) used = entries.reduce((s, e) => s + e.hours, 0);
  const status = isCurrent ? project.status : used !== null ? budgetStatus(used, cap) : null;
  const ratio = isCurrent ? project.month_pct : used !== null ? used / cap : 0;
  const remaining = used !== null ? cap - used : null;

  return (
    <Card className="mb-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-zinc-900">Monthly budget</h2>
          {status && <StatusPill status={status} />}
        </div>
        <div className="flex items-center gap-1 rounded-lg border border-zinc-200 bg-white p-0.5 shadow-[0_1px_2px_rgba(16,24,40,0.04)]">
          <button
            type="button"
            onClick={() => onMonth(shiftMonth(month, -1))}
            aria-label="Previous month"
            className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
          </button>
          <span className="min-w-[8.5rem] px-1 text-center text-sm font-medium text-zinc-800 tabular-nums" aria-live="polite">
            {formatMonth(month)}
          </span>
          <button
            type="button"
            onClick={() => onMonth(shiftMonth(month, 1))}
            disabled={month >= thisMonth}
            aria-label="Next month"
            className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none disabled:pointer-events-none disabled:opacity-30"
          >
            <ChevronRight className="h-4 w-4" aria-hidden />
          </button>
          {!isCurrent && (
            <button
              type="button"
              onClick={() => onMonth(thisMonth)}
              className="ml-0.5 rounded-md px-2 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
            >
              Today
            </button>
          )}
        </div>
      </div>

      {used === null || status === null || remaining === null ? (
        <div className="mt-6">
          <div className="grid grid-cols-2 gap-6 sm:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <div key={i}>
                <Skeleton className="h-3 w-16" />
                <Skeleton className="mt-2 h-8 w-24" />
              </div>
            ))}
          </div>
          <Skeleton className="mt-6 h-3 w-full rounded-full" />
        </div>
      ) : (
        <>
          <div className="mt-6 grid grid-cols-2 gap-6 sm:grid-cols-4">
            <Figure label="Used" value={formatHours(used)} />
            <Figure label="Cap" value={formatHours(cap)} />
            <Figure
              label={remaining < 0 ? "Over by" : "Remaining"}
              value={formatHours(Math.abs(remaining))}
              tone={remaining < 0 ? "rose" : undefined}
            />
            <Figure
              label="% used"
              value={formatPct(ratio)}
              tone={status === "OVER" ? "rose" : status === "WARNING" ? "amber" : undefined}
            />
          </div>
          <div className="mt-6">
            <ProgressBar ratio={ratio} status={status} size="lg" label={`Budget used in ${formatMonth(month)}`} />
            <div className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-xs text-zinc-500">
              <span>
                {status === "OVER"
                  ? `Over cap by ${formatHours(-remaining)}`
                  : status === "WARNING"
                    ? "Within 10% of cap"
                    : "On track"}
                {isCurrent ? " this month" : ` in ${formatMonth(month)}`}
              </span>
              <span className="tabular-nums">90% mark at {formatHours(cap * 0.9)}</span>
            </div>
          </div>
        </>
      )}
    </Card>
  );
}

/* ---------- Time entries ---------- */

function EntriesTable({
  month,
  entries,
  loading,
  error,
  onRetry,
  canLog,
  onLog,
}: {
  month: string;
  entries: TimeEntryOut[] | undefined;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  canLog: boolean;
  onLog: () => void;
}) {
  const total = entries?.reduce((s, e) => s + e.hours, 0) ?? 0;
  return (
    <Card className="overflow-hidden">
      <CardHeader
        title="Time entries"
        description={
          entries && !loading
            ? `${entries.length} ${entries.length === 1 ? "entry" : "entries"} · ${formatHours(total)} in ${formatMonth(month)}`
            : formatMonth(month)
        }
      />
      {error ? (
        <div className="p-5">
          <ErrorAlert title="Couldn't load time entries" message={error} onRetry={onRetry} />
        </div>
      ) : loading || !entries ? (
        <div className="divide-y divide-zinc-100">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="flex items-center gap-4 px-5 py-3">
              <Skeleton className="h-3 w-20" />
              <Skeleton className="h-6 w-6 rounded-full" />
              <Skeleton className="h-3 w-28" />
              <Skeleton className="ml-auto h-3 w-10" />
              <Skeleton className="hidden h-3 w-40 sm:block" />
            </div>
          ))}
        </div>
      ) : entries.length === 0 ? (
        <EmptyState
          icon={Clock}
          title={`No time logged in ${formatMonth(month)}`}
          description={canLog ? "Log your first hours for this month." : "Entries will show here once the team logs time."}
          action={
            canLog ? (
              <Button onClick={onLog}>
                <Plus className="h-4 w-4" aria-hidden />
                Log time
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="max-h-[560px] overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 z-10 bg-white/95 backdrop-blur">
              <tr className="border-b border-zinc-100 text-left text-xs font-medium tracking-wide text-zinc-500 uppercase">
                <th scope="col" className="px-5 py-2.5 font-medium">Date</th>
                <th scope="col" className="px-3 py-2.5 font-medium">Person</th>
                <th scope="col" className="py-2.5 pr-5 pl-3 text-right font-medium sm:pr-3">Hours</th>
                <th scope="col" className="hidden px-5 py-2.5 font-medium sm:table-cell">Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {entries.map((e) => (
                <tr key={e.id} className="hover:bg-zinc-50/80">
                  <td className="py-2.5 pr-3 pl-5 whitespace-nowrap text-zinc-600 tabular-nums">{formatDay(e.date)}</td>
                  <td className="w-full max-w-0 px-3 py-2.5 sm:w-auto sm:max-w-none">
                    <span className="flex min-w-0 items-center gap-2">
                      <Avatar name={e.user.name} size="xs" />
                      <span className="min-w-0">
                        <span className="block truncate font-medium text-zinc-800">{e.user.name}</span>
                        {e.note && (
                          <span className="block truncate text-xs text-zinc-400 sm:hidden" title={e.note}>
                            {e.note}
                          </span>
                        )}
                      </span>
                    </span>
                  </td>
                  <td className="py-2.5 pr-5 pl-3 text-right font-medium whitespace-nowrap text-zinc-900 tabular-nums sm:pr-3">
                    {formatHoursNumber(e.hours)}
                  </td>
                  <td className="hidden max-w-[16rem] px-5 py-2.5 text-zinc-500 sm:table-cell">
                    {e.note ? (
                      <span className="block truncate" title={e.note}>
                        {e.note}
                      </span>
                    ) : (
                      <span className="text-zinc-300" aria-label="No note">
                        —
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot className="sticky bottom-0 bg-zinc-50/95 backdrop-blur">
              <tr className="border-t border-zinc-200/80">
                <td colSpan={2} className="px-5 py-2.5 text-xs font-medium tracking-wide text-zinc-500 uppercase">
                  Total
                </td>
                <td className="py-2.5 pr-5 pl-3 text-right font-semibold text-zinc-900 tabular-nums sm:pr-3">{formatHoursNumber(total)}</td>
                <td className="hidden px-5 py-2.5 sm:table-cell" />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </Card>
  );
}

/* ---------- Team ---------- */

function PersonRow({ user, tag, isMe }: { user: UserOut; tag?: string; isMe: boolean }) {
  return (
    <li className="flex items-center gap-3 py-2">
      <Avatar name={user.name} size="md" className="!h-8 !w-8" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-zinc-900">
          {user.name}
          {isMe && <span className="ml-1.5 text-xs font-normal text-zinc-400">(you)</span>}
        </p>
        <p className="truncate text-xs text-zinc-500">{user.email}</p>
      </div>
      {tag && <Badge tone="indigo">{tag}</Badge>}
    </li>
  );
}

function TeamCard({
  project,
  meId,
  canChangeManager,
  canAdd,
  onChangeManager,
  onAddMember,
}: {
  project: ProjectDetail;
  meId: string;
  canChangeManager: boolean;
  canAdd: boolean;
  onChangeManager: () => void;
  onAddMember: () => void;
}) {
  return (
    <Card>
      <CardHeader title="Team" description={`${project.members.length} ${project.members.length === 1 ? "member" : "members"}`} />
      <div className="px-5 pt-3 pb-4">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">Manager</p>
          {canChangeManager && (
            <button
              type="button"
              onClick={onChangeManager}
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
            >
              <UserRoundCog className="h-3.5 w-3.5" aria-hidden />
              Change manager
            </button>
          )}
        </div>
        {project.manager ? (
          <ul>
            <PersonRow user={project.manager} isMe={project.manager.id === meId} tag="Manager" />
          </ul>
        ) : (
          <p className="py-3 text-sm text-zinc-400">No manager assigned</p>
        )}

        <div className="mt-3 flex items-center justify-between border-t border-zinc-100 pt-4">
          <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">Members</p>
          {canAdd && (
            <button
              type="button"
              onClick={onAddMember}
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden />
              Add member
            </button>
          )}
        </div>
        {project.members.length === 0 ? (
          <p className="py-3 text-sm text-zinc-400">
            No members yet.{canAdd ? " Add people so they can log time." : ""}
          </p>
        ) : (
          <ul className="divide-y divide-zinc-50">
            {project.members.map((m) => (
              <PersonRow key={m.id} user={m} isMe={m.id === meId} tag={m.role !== "MEMBER" ? ROLE_LABEL[m.role] : undefined} />
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

/* ---------- Page ---------- */

type Picker = "manager" | "member" | null;

function ProjectSkeleton() {
  return (
    <>
      <Skeleton className="h-3 w-40" />
      <Skeleton className="mt-4 h-8 w-64" />
      <Skeleton className="mt-2 h-4 w-32" />
      <Card className="mt-8 mb-6 p-6">
        <Skeleton className="h-4 w-32" />
        <div className="mt-6 grid grid-cols-2 gap-6 sm:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-10 w-24" />
          ))}
        </div>
        <Skeleton className="mt-6 h-3 w-full rounded-full" />
      </Card>
      <div className="grid gap-6 lg:grid-cols-3">
        <Skeleton className="h-80 rounded-2xl lg:col-span-2" />
        <Skeleton className="h-80 rounded-2xl" />
      </div>
    </>
  );
}

export function ProjectView({ id }: { id: string }) {
  const { me, openAssistant } = useSession();
  const toast = useToast();
  const [month, setMonth] = useState(currentMonth);
  const [logOpen, setLogOpen] = useState(false);
  const [picker, setPicker] = useState<Picker>(null);
  const [pickerUsers, setPickerUsers] = useState<UserOut[] | undefined>();
  const [pickerLoading, setPickerLoading] = useState(false);
  const [pickerError, setPickerError] = useState<string | null>(null);
  const [pickerNonce, setPickerNonce] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const project = useLoad((s) => api.project(id, s), id);
  const entries = useLoad((s) => api.timeEntries(id, month, s), `${id}:${month}`);

  // Load the people list lazily when a picker opens.
  useEffect(() => {
    if (!picker) return;
    let cancelled = false;
    setPickerLoading(true);
    setPickerError(null);
    setPickerUsers(undefined);
    const load =
      picker === "manager"
        ? api.users("PM")
        : Promise.all([api.users("MEMBER"), api.users("PM")]).then(([a, b]) =>
            [...a, ...b].sort((x, y) => x.name.localeCompare(y.name)),
          );
    load
      .then((u) => !cancelled && setPickerUsers(u))
      .catch((e) => !cancelled && setPickerError(errorMessage(e)))
      .finally(() => !cancelled && setPickerLoading(false));
    return () => {
      cancelled = true;
    };
  }, [picker, pickerNonce]);

  if (project.error && !project.data) {
    if (project.errorStatus === 404 || project.errorStatus === 422) {
      return (
        <Card className="mt-8">
          <EmptyState
            icon={FolderSearch}
            title="Project not found"
            description="It may not exist, or you may not have access to it."
            action={
              <Link href="/dashboard" className={buttonClasses("secondary")}>
                Back to dashboard
              </Link>
            }
          />
        </Card>
      );
    }
    return <ErrorAlert title="Couldn't load the project" message={project.error} onRetry={project.reload} />;
  }
  if (!project.data) return <ProjectSkeleton />;

  const p = project.data;
  const isMember = p.members.some((m) => m.id === me.id);
  const canLog = can(me, "time.log") && isMember;
  const canChangeManager = can(me, "project.assign_manager") && can(me, "user.list");
  const canAdd = canAddMember(me, p) && can(me, "user.list");

  async function confirmPick(user: UserOut) {
    setSaving(true);
    setSaveError(null);
    try {
      const updated =
        picker === "manager" ? await api.setManager(id, user.id) : await api.addMember(id, user.id);
      project.setData(updated);
      toast.success(
        picker === "manager" ? "Manager updated" : "Member added",
        picker === "manager" ? `${user.name} now manages ${updated.name}.` : `${user.name} can now log time on ${updated.name}.`,
      );
      setPicker(null);
    } catch (err) {
      setSaveError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  function onLogged(entry: TimeEntryOut) {
    setLogOpen(false);
    toast.success("Time logged", `${formatHours(entry.hours)} on ${formatDay(entry.date)}.`);
    project.reload();
    const entryMonth = entry.date.slice(0, 7);
    if (entryMonth === month) entries.reload();
    else setMonth(entryMonth);
  }

  return (
    <>
      <PageHeader
        breadcrumbs={[{ label: "Dashboard", href: "/dashboard" }, { label: p.name }]}
        title={p.name}
        meta={<StatusPill status={p.status} />}
        subtitle={
          <>
            {p.client_name} · Cap {formatHours(p.monthly_hour_cap)} / month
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
            {canLog && (
              <Button onClick={() => setLogOpen(true)}>
                <Plus className="h-4 w-4" aria-hidden />
                Log time
              </Button>
            )}
          </>
        }
      />

      <BudgetCard
        project={p}
        month={month}
        onMonth={setMonth}
        entries={entries.data}
        entriesLoading={entries.loading}
      />

      <div className="grid items-start gap-6 lg:grid-cols-3">
        <div className="min-w-0 lg:col-span-2">
          <EntriesTable
            month={month}
            entries={entries.data}
            loading={entries.loading}
            error={entries.error}
            onRetry={entries.reload}
            canLog={canLog}
            onLog={() => setLogOpen(true)}
          />
        </div>
        <TeamCard
          project={p}
          meId={me.id}
          canChangeManager={canChangeManager}
          canAdd={canAdd}
          onChangeManager={() => {
            setSaveError(null);
            setPicker("manager");
          }}
          onAddMember={() => {
            setSaveError(null);
            setPicker("member");
          }}
        />
      </div>

      {canLog && (
        <LogTimeSlideOver
          open={logOpen}
          onClose={() => setLogOpen(false)}
          projectId={id}
          projectName={p.name}
          onLogged={onLogged}
        />
      )}

      <UserPickerModal
        key={picker ?? "closed"}
        open={picker !== null}
        onClose={() => setPicker(null)}
        title={picker === "manager" ? "Change manager" : "Add member"}
        description={
          picker === "manager"
            ? `Choose who manages ${p.name}.`
            : `Members can log time on ${p.name} and see its budget.`
        }
        confirmLabel={picker === "manager" ? "Set as manager" : "Add to project"}
        users={pickerUsers}
        loading={pickerLoading}
        loadError={pickerError}
        onRetry={() => setPickerNonce((n) => n + 1)}
        excludeIds={picker === "manager" ? (p.manager ? [p.manager.id] : []) : p.members.map((m) => m.id)}
        submitting={saving}
        submitError={saveError}
        onConfirm={confirmPick}
        emptyText={picker === "manager" ? "There are no other project managers." : "Everyone is already on this project."}
      />
    </>
  );
}
