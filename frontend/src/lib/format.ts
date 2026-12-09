/** 142.5 → "142.5", 8 → "8", 7.25 → "7.25". */
export function formatHoursNumber(h: number): string {
  return Number(h.toFixed(2)).toLocaleString("en-US", { maximumFractionDigits: 2 });
}

/** "142.5 h" */
export function formatHours(h: number): string {
  return `${formatHoursNumber(h)} h`;
}

/** Ratio → whole percent: 0.9203 → "92%". */
export function formatPct(ratio: number): string {
  return `${Math.round(ratio * 100)}%`;
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  const first = parts[0][0] ?? "";
  const last = parts.length > 1 ? parts[parts.length - 1][0] : "";
  return (first + last).toUpperCase();
}

export const ROLE_LABEL: Record<string, string> = {
  ADMIN: "Admin",
  PM: "Project manager",
  MEMBER: "Member",
};
