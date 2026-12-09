import type { BudgetStatus } from "./types";

/**
 * Mirrors the server's thresholds (docs/SPEC.md "Budget status"). Used only to label
 * past months in the month selector; the current month's status always comes from the API.
 */
export function budgetStatus(used: number, cap: number): BudgetStatus {
  const pct = cap > 0 ? used / cap : 0;
  if (pct > 1) return "OVER";
  if (pct >= 0.9) return "WARNING";
  return "OK";
}
