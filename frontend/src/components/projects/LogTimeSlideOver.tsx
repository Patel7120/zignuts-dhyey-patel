"use client";

import { useState, type FormEvent } from "react";
import { ApiError, api, errorMessage } from "@/lib/api";
import { todayISO } from "@/lib/dates";
import type { TimeEntryOut } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { SlideOver } from "@/components/ui/Dialog";
import { Input, Textarea } from "@/components/ui/Field";
import { ErrorAlert } from "@/components/ui/Alert";

interface Errors {
  date?: string;
  hours?: string;
  note?: string;
}

const QUICK_HOURS = [1, 2, 4, 8];

function validate(date: string, hours: string, note: string, today: string): Errors {
  const e: Errors = {};
  if (!date) e.date = "Pick a date";
  else if (date > today) e.date = "Date cannot be in the future";
  const h = Number(hours);
  if (!hours.trim()) e.hours = "Enter the hours worked";
  else if (!Number.isFinite(h) || h <= 0) e.hours = "Hours must be greater than 0";
  else if (h > 24) e.hours = "Hours can't exceed 24 in a day";
  else if (!/^\d+(\.\d{1,2})?$/.test(hours.trim())) e.hours = "Use at most 2 decimal places";
  if (note.includes("\u0000")) e.note = "Note contains an invalid character";
  return e;
}

export function LogTimeSlideOver({
  open,
  onClose,
  projectId,
  projectName,
  onLogged,
}: {
  open: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
  onLogged: (entry: TimeEntryOut) => void;
}) {
  const today = todayISO();
  const [date, setDate] = useState(today);
  const [hours, setHours] = useState("");
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function reset() {
    setDate(todayISO());
    setHours("");
    setNote("");
    setErrors({});
    setFormError(null);
  }

  function close() {
    if (saving) return;
    reset();
    onClose();
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const v = validate(date, hours, note, today);
    setErrors(v);
    setFormError(null);
    if (Object.keys(v).length) return;
    setSaving(true);
    try {
      const entry = await api.logTime(projectId, {
        date,
        hours: Number(hours),
        note: note.trim() ? note.trim() : null,
      });
      reset();
      onLogged(entry);
    } catch (err) {
      const msg = errorMessage(err);
      if (err instanceof ApiError && err.status === 422 && /future/i.test(msg)) setErrors({ date: msg });
      else if (err instanceof ApiError && err.status === 422 && /hours/i.test(msg)) setErrors({ hours: msg });
      else setFormError(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
    <SlideOver
      open={open}
      onClose={close}
      title="Log time"
      description={projectName}
      footer={
        <>
          <Button variant="secondary" onClick={close} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="log-time-form" loading={saving}>
            Log time
          </Button>
        </>
      }
    >
      <form id="log-time-form" onSubmit={onSubmit} noValidate className="space-y-5">
        {formError && <ErrorAlert title="Couldn't log time" message={formError} />}
        <Input
          label="Date"
          type="date"
          data-autofocus
          max={today}
          value={date}
          onChange={(e) => setDate(e.target.value)}
          error={errors.date}
          required
        />
        <div>
          <Input
            label="Hours"
            type="number"
            inputMode="decimal"
            min={0.25}
            max={24}
            step={0.25}
            placeholder="0.00"
            value={hours}
            onChange={(e) => setHours(e.target.value)}
            error={errors.hours}
            hint="Quarter hours work best, e.g. 1.5 or 7.75."
            suffix="hours"
            className="tabular-nums"
            required
          />
          <div className="mt-2 flex gap-1.5" role="group" aria-label="Quick hours">
            {QUICK_HOURS.map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setHours(String(h))}
                className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-xs font-medium text-zinc-600 tabular-nums hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700 focus-visible:ring-4 focus-visible:ring-indigo-500/30 focus-visible:outline-none"
              >
                {h} h
              </button>
            ))}
          </div>
        </div>
        <Textarea
          label="Note (optional)"
          placeholder="What did you work on?"
          value={note}
          maxLength={1000}
          onChange={(e) => setNote(e.target.value)}
          error={errors.note}
          rows={4}
        />
      </form>
    </SlideOver>
  );
}
