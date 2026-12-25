import { useEffect, useState } from "react";

export type AsyncState<T> =
  | { status: "loading" }
  | { status: "error"; error: string }
  | { status: "empty" }
  | { status: "success"; data: T };

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []): AsyncState<T> {
  const [state, setState] = useState<AsyncState<T>>({ status: "loading" });
  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      if (active) setState({ status: "loading" });
    }, 0);
    fn()
      .then((data) => {
        if (!active) return;
        if (Array.isArray(data) ? data.length === 0 : data == null) {
          setState({ status: "empty" });
        } else {
          setState({ status: "success", data });
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setState({ status: "error", error: err instanceof Error ? err.message : "Unknown error" });
      });
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, deps);
  return state;
}
