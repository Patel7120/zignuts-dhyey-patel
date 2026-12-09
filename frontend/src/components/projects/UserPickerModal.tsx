"use client";

import { useMemo, useState } from "react";
import clsx from "clsx";
import { Check, Search, Users } from "lucide-react";
import { ROLE_LABEL } from "@/lib/format";
import type { UserOut } from "@/lib/types";
import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/Alert";
import { Skeleton } from "@/components/ui/Skeleton";

interface Props {
  open: boolean;
  onClose: () => void;
  title: string;
  description: string;
  confirmLabel: string;
  users: UserOut[] | undefined;
  loading: boolean;
  loadError: string | null;
  onRetry: () => void;
  /** Users already in the role (current manager / existing members). */
  excludeIds: string[];
  submitting: boolean;
  submitError: string | null;
  onConfirm: (user: UserOut) => void;
  emptyText: string;
}

/** Modal with a searchable, keyboard-friendly single-select list of users. */
export function UserPickerModal(props: Props) {
  const { open, onClose, users, excludeIds, onConfirm } = props;
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  const options = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (users ?? [])
      .filter((u) => !excludeIds.includes(u.id))
      .filter((u) => !q || u.name.toLowerCase().includes(q) || u.email.toLowerCase().includes(q));
  }, [users, excludeIds, query]);

  const chosen = options.find((u) => u.id === selected) ?? null;

  function close() {
    setQuery("");
    setSelected(null);
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title={props.title}
      description={props.description}
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Cancel
          </Button>
          <Button disabled={!chosen} loading={props.submitting} onClick={() => chosen && onConfirm(chosen)}>
            {props.confirmLabel}
          </Button>
        </>
      }
    >
      <div className="relative">
        <label htmlFor="user-search" className="sr-only">
          Search people
        </label>
        <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-zinc-400" aria-hidden />
        <input
          id="user-search"
          data-autofocus
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by name or email"
          className="h-10 w-full rounded-lg border border-zinc-200 bg-white pr-3 pl-9 text-sm placeholder:text-zinc-400 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/20 focus:outline-none"
        />
      </div>

      {props.submitError && <ErrorAlert title="Couldn't save" message={props.submitError} className="mt-3" />}

      <div className="mt-3 -mx-1 max-h-72 overflow-y-auto">
        {props.loadError ? (
          <ErrorAlert title="Couldn't load people" message={props.loadError} onRetry={props.onRetry} className="mx-1" />
        ) : props.loading && !users ? (
          <div className="space-y-1 px-1">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="flex items-center gap-3 px-2 py-2">
                <Skeleton className="h-8 w-8 rounded-full" />
                <div className="flex-1 space-y-1.5">
                  <Skeleton className="h-3 w-32" />
                  <Skeleton className="h-2.5 w-44" />
                </div>
              </div>
            ))}
          </div>
        ) : options.length === 0 ? (
          <EmptyState
            icon={Users}
            title={query ? "No matches" : "Nobody to add"}
            description={query ? "Try a different name or email." : props.emptyText}
            className="!py-8"
          />
        ) : (
          <ul role="listbox" aria-label="People" className="space-y-0.5 px-1">
            {options.map((u) => {
              const active = u.id === selected;
              return (
                <li key={u.id} role="option" aria-selected={active}>
                  <button
                    type="button"
                    onClick={() => setSelected(u.id)}
                    onDoubleClick={() => onConfirm(u)}
                    className={clsx(
                      "flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none",
                      active ? "bg-indigo-50 ring-1 ring-indigo-200" : "hover:bg-zinc-50",
                    )}
                  >
                    <Avatar name={u.name} size="md" className="!h-8 !w-8" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-zinc-900">{u.name}</span>
                      <span className="block truncate text-xs text-zinc-500">{u.email}</span>
                    </span>
                    <Badge tone="neutral">{ROLE_LABEL[u.role] ?? u.role}</Badge>
                    <Check
                      className={clsx("h-4 w-4 text-indigo-600", active ? "opacity-100" : "opacity-0")}
                      aria-hidden
                    />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </Modal>
  );
}
