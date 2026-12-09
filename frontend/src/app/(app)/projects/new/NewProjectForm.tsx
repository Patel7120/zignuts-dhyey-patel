"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FolderPlus, Lock } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { can } from "@/lib/permissions";
import { useSession } from "@/components/shell/SessionContext";
import { PageHeader } from "@/components/shell/PageHeader";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";
import { ErrorAlert } from "@/components/ui/Alert";
import { EmptyState } from "@/components/ui/EmptyState";
import { useToast } from "@/components/ui/Toast";

interface Errors {
  name?: string;
  client_name?: string;
  cap?: string;
}

function validate(name: string, client: string, cap: string): Errors {
  const e: Errors = {};
  if (!name.trim()) e.name = "Give the project a name";
  else if (name.trim().length > 200) e.name = "Keep it under 200 characters";
  if (!client.trim()) e.client_name = "Who is this project for?";
  else if (client.trim().length > 200) e.client_name = "Keep it under 200 characters";
  const n = Number(cap);
  if (!cap.trim()) e.cap = "Set a monthly hour cap";
  else if (!Number.isFinite(n) || n <= 0) e.cap = "The cap must be greater than 0";
  else if (n > 9999.99) e.cap = "The cap can be at most 9,999.99 hours";
  else if (!/^\d+(\.\d{1,2})?$/.test(cap.trim())) e.cap = "Use at most 2 decimal places";
  return e;
}

export function NewProjectForm() {
  const { me } = useSession();
  const router = useRouter();
  const toast = useToast();
  const [name, setName] = useState("");
  const [client, setClient] = useState("");
  const [cap, setCap] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const crumbs = [{ label: "Dashboard", href: "/dashboard" }, { label: "New project" }];

  if (!can(me, "project.create")) {
    return (
      <>
        <PageHeader title="New project" breadcrumbs={crumbs} />
        <Card className="mx-auto max-w-xl">
          <EmptyState
            icon={Lock}
            title="You can't create projects"
            description="Your role doesn't include creating projects. Ask an admin or project manager."
            action={
              <Link href="/dashboard" className={buttonClasses("secondary")}>
                Back to dashboard
              </Link>
            }
          />
        </Card>
      </>
    );
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const v = validate(name, client, cap);
    setErrors(v);
    setFormError(null);
    if (Object.keys(v).length) return;
    setSaving(true);
    try {
      const p = await api.createProject({
        name: name.trim(),
        client_name: client.trim(),
        monthly_hour_cap: Number(cap),
      });
      toast.success("Project created", `${p.name} is ready for time entries.`);
      router.push(`/projects/${p.id}`);
    } catch (err) {
      setFormError(errorMessage(err));
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader
        title="New project"
        subtitle="Set up a project with a monthly hour budget."
        breadcrumbs={crumbs}
      />
      <Card className="mx-auto max-w-xl">
        <div className="flex items-center gap-3 border-b border-zinc-100 px-6 py-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <FolderPlus className="h-5 w-5" aria-hidden />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-zinc-900">Project details</h2>
            <p className="text-xs text-zinc-500">
              {can(me, "project.be_manager")
                ? "You'll be the project manager. Add team members afterwards."
                : "Assign a manager and add team members afterwards."}
            </p>
          </div>
        </div>
        <form onSubmit={onSubmit} noValidate className="space-y-5 p-6">
          {formError && <ErrorAlert title="Couldn't create the project" message={formError} />}
          <Input
            label="Project name"
            placeholder="e.g. Website redesign"
            autoFocus
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={errors.name}
          />
          <Input
            label="Client"
            placeholder="e.g. Acme Corp"
            maxLength={200}
            value={client}
            onChange={(e) => setClient(e.target.value)}
            error={errors.client_name}
          />
          <Input
            label="Monthly hour cap"
            type="number"
            inputMode="decimal"
            min={0.01}
            max={9999.99}
            step={0.01}
            placeholder="160"
            suffix="h / month"
            className="tabular-nums"
            value={cap}
            onChange={(e) => setCap(e.target.value)}
            error={errors.cap}
            hint="Projects turn amber at 90% of the cap and red once they go over."
          />
          <div className="flex justify-end gap-2 border-t border-zinc-100 pt-5">
            <Link href="/dashboard" className={buttonClasses("secondary")}>
              Cancel
            </Link>
            <Button type="submit" loading={saving}>
              Create project
            </Button>
          </div>
        </form>
      </Card>
    </>
  );
}
