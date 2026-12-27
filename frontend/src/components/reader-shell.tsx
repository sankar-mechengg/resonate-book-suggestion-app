"use client";

import { LibraryBig, PenLine, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, use, useEffect } from "react";
import { useApi } from "@/lib/api";
import type { Me } from "@/lib/types";
import { DemoNotice, ErrorNote, Hum, ThemeToggle, Wordmark } from "./brand";

const MeContext = createContext<{ me: Me; reloadMe: () => Promise<void> } | null>(null);

export function useMe() {
  const value = use(MeContext);
  if (!value) throw new Error("useMe needs ReaderShell");
  return value;
}

const LINKS = [
  { href: "/begin", label: "New conversation", short: "New", icon: PenLine },
  { href: "/shelf", label: "My shelf", short: "Shelf", icon: LibraryBig },
  { href: "/account", label: "Account", short: "Account", icon: UserRound },
];

export function ReaderShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { data: me, error, reload } = useApi<Me>("/auth/me");

  const signedOut = error?.status === 401;
  const mustChange = me?.must_change_password && pathname !== "/account";
  useEffect(() => {
    if (signedOut) router.replace("/login");
    else if (mustChange) router.replace("/account");
  }, [signedOut, mustChange, router]);

  return (
    <>
      <DemoNotice />
      <header className="sticky top-0 z-20 border-b border-line bg-paper">
        <div className="wrap flex h-16 items-center justify-between gap-2">
          <Wordmark href="/shelf" />
          <nav className="ui flex items-center" aria-label="Main">
            {LINKS.map(({ href, label, short, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                aria-label={label}
                aria-current={pathname === href ? "page" : undefined}
                className="flex h-11 items-center gap-2 rounded-[3px] px-2.5 aria-[current]:text-pencil sm:px-3"
              >
                <Icon className="size-5 md:size-4" aria-hidden />
                <span className="hidden md:inline">{short === "New" ? label : short}</span>
              </Link>
            ))}
            <ThemeToggle />
          </nav>
        </div>
      </header>
      {me && !mustChange ? (
        <MeContext value={{ me, reloadMe: reload }}>{children}</MeContext>
      ) : (
        <div className="grid grow place-items-center p-8">
          {error && !signedOut ? (
            <ErrorNote onRetry={reload}>{error.message}</ErrorNote>
          ) : (
            <Hum label="Opening" />
          )}
        </div>
      )}
    </>
  );
}
