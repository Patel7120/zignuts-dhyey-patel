/**
 * Only follow a `?next=` target when it resolves to this origin; otherwise /dashboard.
 * Prevents open redirects like `//evil.com` or `https://evil.com`.
 */
export function safeNext(next: string | null | undefined, origin: string): string {
  const fallback = "/dashboard";
  if (!next) return fallback;
  try {
    const url = new URL(next, origin);
    if (url.origin !== origin) return fallback;
    if (url.pathname.startsWith("/login")) return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}
