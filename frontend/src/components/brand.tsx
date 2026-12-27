"use client";

import { Moon, Sun } from "lucide-react";
import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Status } from "@/lib/types";

/** Two pages either side of a spine, spreading like sound. */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M16 6v20" />
        <path d="M11 9c-2.800 4.200-2.800 9.800 0 14" />
        <path d="M21 9c2.800 4.200 2.800 9.800 0 14" />
        <path d="M6.500 6c-4.300 6-4.300 14 0 20" opacity=".55" />
        <path d="M25.500 6c4.300 6 4.300 14 0 20" opacity=".55" />
      </g>
    </svg>
  );
}

export function Wordmark({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="flex items-center gap-2.5 font-display text-2xl leading-none">
      <Mark />
      Resonate
    </Link>
  );
}

export function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      // Private browsing: the choice lasts for this page only.
    }
  }
  return (
    <button
      type="button"
      onClick={toggle}
      className="grid size-11 place-items-center rounded-[3px]"
      aria-label="Switch between light and dark"
      title="Switch between light and dark"
    >
      <Moon className="size-5 [[data-theme=dark]_&]:hidden" aria-hidden />
      <Sun className="hidden size-5 [[data-theme=dark]_&]:block" aria-hidden />
    </button>
  );
}

/** Shown wherever replies are simulated, so nobody mistakes them for real ones. */
export function DemoNotice() {
  const { data } = useApi<Status>("/status");
  if (!data?.demo) return null;
  return (
    <p className="ui bg-pencil-wash px-4 py-2 text-center">
      Demo mode: replies are simulated and the books are not matched to you.
    </p>
  );
}

export function Hum({ label }: { label: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-3">
      <span className="hum flex h-5 items-center gap-1" aria-hidden>
        {[0, 1, 2, 3, 4].map((i) => (
          <i
            key={i}
            className="h-full w-0.5 rounded bg-pencil"
            style={{ animationDelay: `${Math.abs(i - 2) * 0.16}s` }}
          />
        ))}
      </span>
      <span className="ui text-soft">{label}</span>
    </span>
  );
}

export function ErrorNote({ children, onRetry }: { children: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="ui flex flex-wrap items-center gap-x-4 gap-y-2 text-alert">
      <span>{children}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="link font-semibold">
          Try again
        </button>
      )}
    </div>
  );
}
