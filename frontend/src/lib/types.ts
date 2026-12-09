// Mirrors the schemas in docs/SPEC.md exactly. Hours, caps and month_pct are JSON numbers.

export type Role = "ADMIN" | "PM" | "MEMBER";
export type BudgetStatus = "OK" | "WARNING" | "OVER";

export interface UserOut {
  id: string;
  email: string;
  name: string;
  role: Role;
}

export interface MeOut extends UserOut {
  permissions: string[];
}

export interface ProjectSummary {
  id: string;
  name: string;
  client_name: string;
  monthly_hour_cap: number;
  manager: UserOut | null;
  month_used_hours: number;
  /** Ratio: 0.92 = 92%. */
  month_pct: number;
  status: BudgetStatus;
}

export interface ProjectDetail extends ProjectSummary {
  members: UserOut[];
}

export interface TimeEntryOut {
  id: string;
  project_id: string;
  user: UserOut;
  /** ISO date, YYYY-MM-DD. */
  date: string;
  hours: number;
  note: string | null;
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface ProjectCreateIn {
  name: string;
  client_name: string;
  monthly_hour_cap: number;
}

export interface TimeEntryCreateIn {
  date: string;
  hours: number;
  note?: string | null;
}

export interface AskOut {
  answer: string;
}
