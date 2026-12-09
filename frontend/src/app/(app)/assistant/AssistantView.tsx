"use client";

import { Lock, ShieldCheck } from "lucide-react";
import { can } from "@/lib/permissions";
import { useSession } from "@/components/shell/SessionContext";
import { PageHeader } from "@/components/shell/PageHeader";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { AssistantChat } from "@/components/assistant/AssistantChat";

export function AssistantView() {
  const { me } = useSession();
  return (
    <>
      <PageHeader
        title="Assistant"
        subtitle="Ask about hours, budgets and teams in plain English."
        breadcrumbs={[{ label: "Dashboard", href: "/dashboard" }, { label: "Assistant" }]}
        meta={
          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
            Scoped to your projects
          </span>
        }
      />
      {can(me, "assistant.ask") ? (
        <Card className="flex h-[calc(100vh-15rem)] min-h-[480px] flex-col overflow-hidden">
          <AssistantChat />
        </Card>
      ) : (
        <Card>
          <EmptyState
            icon={Lock}
            title="Assistant unavailable"
            description="Your account doesn't have access to the AI assistant."
          />
        </Card>
      )}
    </>
  );
}
