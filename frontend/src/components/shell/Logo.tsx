import clsx from "clsx";
import { Clock3 } from "lucide-react";

export function LogoMark({ className, inverted }: { className?: string; inverted?: boolean }) {
  return (
    <span
      className={clsx(
        "flex h-8 w-8 items-center justify-center rounded-lg",
        inverted
          ? "bg-white/15 text-white ring-1 ring-white/25"
          : "bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm shadow-indigo-600/30",
        className,
      )}
    >
      <Clock3 className="h-4.5 w-4.5" strokeWidth={2.25} aria-hidden />
    </span>
  );
}

export function Logo({ inverted }: { inverted?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark inverted={inverted} />
      <span className={clsx("text-[15px] font-semibold tracking-tight", inverted ? "text-white" : "text-zinc-900")}>
        TimeTrack
      </span>
    </span>
  );
}
