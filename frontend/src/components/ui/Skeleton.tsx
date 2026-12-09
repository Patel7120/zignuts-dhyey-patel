import clsx from "clsx";

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={clsx("rounded-md bg-zinc-200/70 motion-safe:animate-pulse", className)} />;
}
