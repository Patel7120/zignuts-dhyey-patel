import type {
  AskOut,
  LoginIn,
  MeOut,
  ProjectCreateIn,
  ProjectDetail,
  ProjectSummary,
  TimeEntryCreateIn,
  TimeEntryOut,
  UserOut,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FALLBACK: Record<number, string> = {
  400: "The request was invalid.",
  401: "Your session has expired. Please sign in again.",
  403: "You don't have permission to do that.",
  404: "Not found, or you don't have access to it.",
  422: "Please check the values you entered.",
  500: "Something went wrong on the server.",
  502: "An upstream service failed. Please try again.",
  503: "The service is temporarily unavailable.",
};

interface ValidationItem {
  loc?: (string | number)[];
  msg?: string;
}

/** Turn FastAPI's `{detail}` (string or 422 list) into one readable sentence. */
function readableDetail(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) {
    return (detail as ValidationItem[])
      .map((d) => {
        const field = d.loc?.filter((p) => p !== "body").join(".");
        const msg = (d.msg ?? "Invalid value").replace(/^Value error, /, "");
        return field ? `${field.replace(/_/g, " ")}: ${msg}` : msg;
      })
      .join(" · ");
  }
  return FALLBACK[status] ?? `Request failed (${status}).`;
}

function redirectToLogin() {
  if (typeof window === "undefined") return;
  if (window.location.pathname.startsWith("/login")) return;
  const next = window.location.pathname + window.location.search;
  window.location.assign(`/login?next=${encodeURIComponent(next)}`);
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  /** Login itself returns 401 for bad credentials; don't bounce to /login. */
  noAuthRedirect?: boolean;
  signal?: AbortSignal;
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: opts.method ?? "GET",
      credentials: "include",
      headers: opts.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
      cache: "no-store",
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }

  if (res.status === 401 && !opts.noAuthRedirect) {
    redirectToLogin();
    throw new ApiError(401, FALLBACK[401]);
  }
  if (res.status === 204) return undefined as T;

  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, readableDetail(body, res.status));
  return body as T;
}

export const api = {
  login: (body: LoginIn) =>
    request<UserOut>("/auth/login", { method: "POST", body, noAuthRedirect: true }),
  logout: () => request<void>("/auth/logout", { method: "POST", noAuthRedirect: true }),
  me: (signal?: AbortSignal) => request<MeOut>("/auth/me", { signal }),

  projects: (signal?: AbortSignal) => request<ProjectSummary[]>("/projects", { signal }),
  project: (id: string, signal?: AbortSignal) =>
    request<ProjectDetail>(`/projects/${encodeURIComponent(id)}`, { signal }),
  createProject: (body: ProjectCreateIn) =>
    request<ProjectSummary>("/projects", { method: "POST", body }),
  setManager: (id: string, userId: string) =>
    request<ProjectDetail>(`/projects/${encodeURIComponent(id)}/manager`, {
      method: "PUT",
      body: { user_id: userId },
    }),
  addMember: (id: string, userId: string) =>
    request<ProjectDetail>(`/projects/${encodeURIComponent(id)}/members`, {
      method: "POST",
      body: { user_id: userId },
    }),

  timeEntries: (id: string, month: string, signal?: AbortSignal) =>
    request<TimeEntryOut[]>(
      `/projects/${encodeURIComponent(id)}/time-entries?month=${encodeURIComponent(month)}`,
      { signal },
    ),
  logTime: (id: string, body: TimeEntryCreateIn) =>
    request<TimeEntryOut>(`/projects/${encodeURIComponent(id)}/time-entries`, {
      method: "POST",
      body,
    }),

  users: (role?: "PM" | "MEMBER", signal?: AbortSignal) =>
    request<UserOut[]>(role ? `/users?role=${role}` : "/users", { signal }),

  ask: (question: string) =>
    request<AskOut>("/assistant/ask", { method: "POST", body: { question } }),
};

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error && err.message) return err.message;
  return "Something went wrong.";
}
