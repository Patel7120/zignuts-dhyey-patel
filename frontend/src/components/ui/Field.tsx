import {
  forwardRef,
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import clsx from "clsx";
import { ChevronDown, CircleAlert } from "lucide-react";

const control = clsx(
  "block w-full rounded-lg border bg-white text-sm text-zinc-900 placeholder:text-zinc-400",
  "shadow-[0_1px_2px_rgba(16,24,40,0.04)] motion-safe:transition-all motion-safe:duration-150",
  "focus:outline-none focus:ring-4 disabled:bg-zinc-50 disabled:text-zinc-500",
);
const ok = "border-zinc-200 hover:border-zinc-300 focus:border-indigo-500 focus:ring-indigo-500/20";
const bad = "border-rose-300 focus:border-rose-500 focus:ring-rose-500/20";

interface FieldProps {
  label: string;
  hint?: ReactNode;
  error?: string | null;
  id?: string;
  className?: string;
  children: (props: { id: string; describedBy?: string; invalid: boolean }) => ReactNode;
}

export function Field({ label, hint, error, id, className, children }: FieldProps) {
  const auto = useId();
  const fieldId = id ?? auto;
  const hintId = hint ? `${fieldId}-hint` : undefined;
  const errId = error ? `${fieldId}-err` : undefined;
  const describedBy = [errId, hintId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={className}>
      <label htmlFor={fieldId} className="mb-1.5 block text-sm font-medium text-zinc-700">
        {label}
      </label>
      {children({ id: fieldId, describedBy, invalid: !!error })}
      {error ? (
        <p id={errId} className="mt-1.5 flex items-center gap-1 text-xs text-rose-600">
          <CircleAlert className="h-3.5 w-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      ) : hint ? (
        <p id={hintId} className="mt-1.5 text-xs text-zinc-500">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

type Common = { label: string; hint?: ReactNode; error?: string | null; wrapperClassName?: string };

export const Input = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement> & Common & { suffix?: ReactNode; leading?: ReactNode }
>(function Input({ label, hint, error, wrapperClassName, className, suffix, leading, id, ...rest }, ref) {
  return (
    <Field label={label} hint={hint} error={error} id={id} className={wrapperClassName}>
      {(f) => (
        <div className="relative">
          {leading && (
            <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-zinc-400">
              {leading}
            </span>
          )}
          <input
            ref={ref}
            id={f.id}
            aria-invalid={f.invalid || undefined}
            aria-describedby={f.describedBy}
            className={clsx(control, f.invalid ? bad : ok, "h-10", leading ? "pl-9" : "pl-3", suffix ? "pr-20" : "pr-3", className)}
            {...rest}
          />
          {suffix && (
            <span className="absolute inset-y-0 right-3 flex items-center text-sm text-zinc-400">
              {suffix}
            </span>
          )}
        </div>
      )}
    </Field>
  );
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & Common>(
  function Select({ label, hint, error, wrapperClassName, className, children, id, ...rest }, ref) {
    return (
      <Field label={label} hint={hint} error={error} id={id} className={wrapperClassName}>
        {(f) => (
          <div className="relative">
            <select
              ref={ref}
              id={f.id}
              aria-invalid={f.invalid || undefined}
              aria-describedby={f.describedBy}
              className={clsx(control, f.invalid ? bad : ok, "h-10 appearance-none pr-9 pl-3", className)}
              {...rest}
            >
              {children}
            </select>
            <ChevronDown
              className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-zinc-400"
              aria-hidden
            />
          </div>
        )}
      </Field>
    );
  },
);

export const Textarea = forwardRef<
  HTMLTextAreaElement,
  TextareaHTMLAttributes<HTMLTextAreaElement> & Common
>(function Textarea({ label, hint, error, wrapperClassName, className, id, ...rest }, ref) {
  return (
    <Field label={label} hint={hint} error={error} id={id} className={wrapperClassName}>
      {(f) => (
        <textarea
          ref={ref}
          id={f.id}
          aria-invalid={f.invalid || undefined}
          aria-describedby={f.describedBy}
          className={clsx(control, f.invalid ? bad : ok, "min-h-[88px] px-3 py-2.5", className)}
          {...rest}
        />
      )}
    </Field>
  );
});
