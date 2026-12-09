"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { LayoutDashboard, LogOut, Menu, Sparkles, X } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { can } from "@/lib/permissions";
import { ROLE_LABEL } from "@/lib/format";
import type { MeOut } from "@/lib/types";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { ErrorAlert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";
import { SlideOver } from "@/components/ui/Dialog";
import { AssistantChat } from "@/components/assistant/AssistantChat";
import { Logo } from "./Logo";
import { SessionProvider } from "./SessionContext";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, match: ["/dashboard", "/projects"] },
  { href: "/assistant", label: "Assistant", icon: Sparkles, match: ["/assistant"] },
];

function NavLinks({ pathname, onNavigate }: { pathname: string; onNavigate?: () => void }) {
  return (
    <ul className="space-y-0.5">
      {NAV.map((item) => {
        const active = item.match.some((m) => pathname === m || pathname.startsWith(`${m}/`));
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium motion-safe:transition-colors motion-safe:duration-150",
                "focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none",
                active ? "bg-indigo-50 text-indigo-700" : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900",
              )}
            >
              <item.icon className={clsx("h-4 w-4", active ? "text-indigo-600" : "text-zinc-400")} aria-hidden />
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function UserBlock({ me, onSignOut, signingOut }: { me: MeOut; onSignOut: () => void; signingOut: boolean }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-zinc-200/80 bg-zinc-50/60 p-3">
      <Avatar name={me.name} size="md" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-zinc-900">{me.name}</p>
        <Badge tone="indigo" className="mt-0.5 !px-1.5 !py-0 !text-[11px]">
          {ROLE_LABEL[me.role] ?? me.role}
        </Badge>
      </div>
      <button
        type="button"
        onClick={onSignOut}
        disabled={signingOut}
        aria-label="Sign out"
        title="Sign out"
        className="rounded-lg p-2 text-zinc-400 hover:bg-white hover:text-zinc-700 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none disabled:opacity-50"
      >
        <LogOut className="h-4 w-4" aria-hidden />
      </button>
    </div>
  );
}

function ShellSkeleton() {
  return (
    <div className="min-h-screen lg:pl-64">
      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-zinc-200/80 bg-white p-4 lg:block">
        <Skeleton className="h-8 w-32" />
        <div className="mt-8 space-y-2">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      </aside>
      <div className="px-6 py-8 lg:px-10">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="mt-3 h-8 w-56" />
        <div className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-28 rounded-2xl" />
          ))}
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [me, setMe] = useState<MeOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const loadMe = useCallback(() => {
    const ctrl = new AbortController();
    setError(null);
    api
      .me(ctrl.signal)
      .then(setMe)
      .catch((e) => {
        if ((e as Error).name !== "AbortError") setError(errorMessage(e));
      });
    return () => ctrl.abort();
  }, []);

  useEffect(() => loadMe(), [loadMe]);

  const openAssistant = useCallback(() => setAskOpen(true), []);

  async function signOut() {
    setSigningOut(true);
    try {
      await api.logout();
    } catch {
      // The cookie may already be gone; continue to the login page regardless.
    }
    window.location.assign("/login");
  }

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <ErrorAlert title="Couldn't load your account" message={error} onRetry={loadMe} className="max-w-md" />
      </div>
    );
  }
  if (!me) return <ShellSkeleton />;

  const canAsk = can(me, "assistant.ask");

  return (
    <SessionProvider value={{ me, openAssistant }}>
      <div className="min-h-screen lg:pl-64">
        {/* Desktop sidebar */}
        <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-zinc-200/80 bg-white lg:flex">
          <div className="flex h-16 items-center px-5">
            <Link href="/dashboard" className="rounded-lg focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none">
              <Logo />
            </Link>
          </div>
          <nav aria-label="Main" className="flex-1 px-3 py-4">
            <p className="mb-2 px-3 text-[11px] font-medium tracking-wide text-zinc-400 uppercase">Workspace</p>
            <NavLinks pathname={pathname} />
            {canAsk && (
              <button
                type="button"
                onClick={openAssistant}
                className="mt-6 flex w-full items-center gap-3 rounded-xl border border-indigo-100 bg-gradient-to-br from-indigo-50 to-violet-50 px-3 py-3 text-left focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none hover:border-indigo-200"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white text-indigo-600 shadow-sm">
                  <Sparkles className="h-4 w-4" aria-hidden />
                </span>
                <span>
                  <span className="block text-sm font-medium text-indigo-900">Ask AI</span>
                  <span className="block text-xs text-indigo-700/70">Questions about your projects</span>
                </span>
              </button>
            )}
          </nav>
          <div className="p-3">
            <UserBlock me={me} onSignOut={signOut} signingOut={signingOut} />
          </div>
        </aside>

        {/* Mobile top bar */}
        <div className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-zinc-200/80 bg-white/90 px-4 backdrop-blur lg:hidden">
          <Link href="/dashboard">
            <Logo />
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
            className="rounded-lg p-2 text-zinc-600 hover:bg-zinc-100 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
          >
            {mobileOpen ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
        {mobileOpen && (
          <div className="sticky top-14 z-20 border-b border-zinc-200/80 bg-white px-4 pt-3 pb-4 shadow-sm lg:hidden">
            <nav aria-label="Main mobile">
              <NavLinks pathname={pathname} onNavigate={() => setMobileOpen(false)} />
            </nav>
            <div className="mt-3">
              <UserBlock me={me} onSignOut={signOut} signingOut={signingOut} />
            </div>
          </div>
        )}

        <main className="mx-auto max-w-7xl px-6 py-8 lg:px-10">{children}</main>
      </div>

      {canAsk && (
        <SlideOver
          open={askOpen}
          onClose={() => setAskOpen(false)}
          title="Ask AI"
          description="Answers come only from projects you can access."
          wide
          bodyClassName="flex flex-col"
        >
          <AssistantChat compact />
        </SlideOver>
      )}
    </SessionProvider>
  );
}
