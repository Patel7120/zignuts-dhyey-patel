import clsx from "clsx";
import { initials } from "@/lib/format";

const PALETTE = [
  "bg-indigo-100 text-indigo-700",
  "bg-violet-100 text-violet-700",
  "bg-sky-100 text-sky-700",
  "bg-teal-100 text-teal-700",
  "bg-emerald-100 text-emerald-700",
  "bg-amber-100 text-amber-800",
  "bg-orange-100 text-orange-700",
  "bg-rose-100 text-rose-700",
  "bg-fuchsia-100 text-fuchsia-700",
  "bg-cyan-100 text-cyan-700",
];

function colourFor(name: string) {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

const OVERLAP = { xs: "-ml-1", sm: "-ml-1.5", md: "-ml-2", lg: "-ml-2.5" };
const SIZES = { xs: "h-6 w-6 text-[10px]", sm: "h-7 w-7 text-[11px]", md: "h-9 w-9 text-xs", lg: "h-11 w-11 text-sm" };

export function Avatar({
  name,
  size = "sm",
  className,
}: {
  name: string;
  size?: keyof typeof SIZES;
  className?: string;
}) {
  return (
    <span
      title={name}
      aria-hidden
      className={clsx(
        "inline-flex shrink-0 items-center justify-center rounded-full font-semibold select-none",
        colourFor(name),
        SIZES[size],
        className,
      )}
    >
      {initials(name)}
    </span>
  );
}

export function AvatarStack({
  names,
  max = 4,
  size = "sm",
}: {
  names: string[];
  max?: number;
  size?: keyof typeof SIZES;
}) {
  const shown = names.slice(0, max);
  const rest = names.length - shown.length;
  return (
    <div className="flex items-center" aria-label={names.join(", ")} role="img">
      {shown.map((n, i) => (
        <Avatar key={`${n}-${i}`} name={n} size={size} className={clsx("ring-2 ring-white", i > 0 && OVERLAP[size])} />
      ))}
      {rest > 0 && (
        <span
          className={clsx(
            "inline-flex items-center justify-center rounded-full bg-zinc-100 font-semibold text-zinc-600 ring-2 ring-white",
            SIZES[size],
            OVERLAP[size],
          )}
          aria-hidden
        >
          +{rest}
        </span>
      )}
    </div>
  );
}
