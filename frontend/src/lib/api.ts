"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export async function api<T = void>(path: string, method: Method = "GET", body?: unknown) {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: method === "GET" ? undefined : { "Content-Type": "application/json" },
      body: method === "GET" || method === "DELETE" ? undefined : JSON.stringify(body ?? {}),
      cache: "no-store",
    });
  } catch {
    throw new ApiError("You seem to be offline. Check your connection and try again.", 0);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : null;
    throw new ApiError(
      detail ?? "Resonate is not answering right now. Please try again in a moment.",
      response.status,
    );
  }
  return data as T;
}

export function errorText(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

/** Loads a path, and keeps reloading it every `pollMs` while `polling` says so. */
export function useApi<T>(
  path: string,
  { polling, pollMs = 2000 }: { polling?: (data: T) => boolean; pollMs?: number } = {},
) {
  const [state, setState] = useState<{ path: string; data?: T; error?: ApiError }>({ path });
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const ticket = ++latest.current;
    try {
      const data = await api<T>(path);
      if (ticket === latest.current) setState({ path, data });
    } catch (error) {
      if (ticket === latest.current) {
        // Keep showing what we have when a refresh fails.
        setState((old) => ({
          path,
          data: old.path === path ? old.data : undefined,
          error: error as ApiError,
        }));
      }
    }
  }, [path]);

  const setData = useCallback(
    (data: T) => {
      latest.current++;
      setState({ path, data });
    },
    [path],
  );

  useEffect(() => {
    void reload();
  }, [reload]);

  const current = state.path === path ? state : { path };
  const data = "data" in current ? (current.data as T | undefined) : undefined;
  const shouldPoll = data !== undefined && !!polling?.(data);
  useEffect(() => {
    if (!shouldPoll) return;
    const timer = setInterval(() => void reload(), pollMs);
    return () => clearInterval(timer);
  }, [shouldPoll, pollMs, reload]);

  const error = "error" in current ? (current.error as ApiError | undefined) : undefined;
  return { data, error, reload, setData };
}
