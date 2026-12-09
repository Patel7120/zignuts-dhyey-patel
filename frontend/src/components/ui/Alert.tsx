import type { ReactNode } from "react";
import clsx from "clsx";
import { CircleAlert, RotateCw } from "lucide-react";
import { Button } from "./Button";

/** Inline error with an optional Retry button. */
export function ErrorAlert({
  title = "Something went wrong",
  message,
  onRetry,
  className,
}: {
  title?: string;
  message: ReactNode;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={clsx(
        "flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50/70 px-4 py-3 text-sm",
        className,
      )}
    >
      <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-rose-900">{title}</p>
        <p className="mt-0.5 text-rose-800/90">{message}</p>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RotateCw className="h-3.5 w-3.5" aria-hidden />
          Retry
        </Button>
      )}
    </div>
  );
}
