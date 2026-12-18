// Shared data hooks: polling, loading/error states, toasts.

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from './client';

export interface AsyncState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

/** Poll `fn` every `intervalMs` (0 = once). */
export function usePoll<T>(fn: () => Promise<T>, intervalMs = 5000, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const reload = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const run = async () => {
      try {
        const d = await fnRef.current();
        if (alive) { setData(d); setError(null); }
      } catch (e) {
        if (alive) setError(e instanceof ApiError ? e.message : String(e));
      } finally {
        if (alive) setLoading(false);
      }
    };
    run();
    if (intervalMs > 0) {
      timer = window.setInterval(run, intervalMs);
    }
    return () => { alive = false; if (timer) window.clearInterval(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick, intervalMs, ...deps]);

  return { data, error, loading, reload };
}

// ------------------------------------------------------------------ toasts
export interface Toast { id: number; kind: 'info' | 'success' | 'error'; text: string }
let toastListeners: Array<(t: Toast) => void> = [];
let toastSeq = 1;

export function toast(kind: Toast['kind'], text: string): void {
  const t = { id: toastSeq++, kind, text };
  toastListeners.forEach((l) => l(t));
}

export function useToasts(): { toasts: Toast[]; dismiss: (id: number) => void } {
  const [toasts, setToasts] = useState<Toast[]>([]);
  useEffect(() => {
    const l = (t: Toast) => {
      setToasts((prev) => [...prev, t]);
      window.setTimeout(() => setToasts((prev) => prev.filter((x) => x.id !== t.id)), 5200);
    };
    toastListeners.push(l);
    return () => { toastListeners = toastListeners.filter((x) => x !== l); };
  }, []);
  return { toasts, dismiss: (id: number) => setToasts((prev) => prev.filter((t) => t.id !== id)) };
}

// ------------------------------------------------------------------ misc
export function useNow(intervalMs = 1000): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = window.setInterval(() => setNow(new Date()), intervalMs);
    return () => window.clearInterval(t);
  }, [intervalMs]);
  return now;
}

export function fmt(n: number | null | undefined, digits = 1, fallback = '—'): string {
  if (n === null || n === undefined || Number.isNaN(n)) return fallback;
  return n.toFixed(digits);
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit',
  });
}

export function relTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return `${Math.max(0, Math.round(diff))}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
  return `${Math.round(diff / 86400)}d ago`;
}
