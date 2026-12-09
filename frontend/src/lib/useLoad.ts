"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage } from "./api";

export interface LoadState<T> {
  data: T | undefined;
  error: string | null;
  /** HTTP status of the last error (0 = network), or null. */
  errorStatus: number | null;
  loading: boolean;
  reload: () => void;
  /** Replace data locally (e.g. with a fresh response from a mutation). */
  setData: (value: T) => void;
}

/**
 * Fetch on mount and whenever `key` changes. Aborts stale requests.
 * Keeps the previous data while refetching so the UI doesn't flash.
 */
export function useLoad<T>(fn: (signal: AbortSignal) => Promise<T>, key: string): LoadState<T> {
  const fnRef = useRef(fn);
  useEffect(() => {
    fnRef.current = fn;
  });
  const [data, setData] = useState<T | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    setLoading(true);
    setError(null);
    setErrorStatus(null);
    fnRef.current(ctrl.signal)
      .then((d) => {
        if (!ctrl.signal.aborted) setData(d);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted && (e as Error).name !== "AbortError") {
          setError(errorMessage(e));
          setErrorStatus(e instanceof ApiError ? e.status : null);
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, [key, nonce]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  return { data, error, errorStatus, loading, reload, setData };
}
