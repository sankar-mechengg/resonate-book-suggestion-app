import type { Metadata } from "next";
import { ReaderShell } from "@/components/reader-shell";

export const metadata: Metadata = { robots: { index: false } };

export default function ReaderLayout({ children }: { children: React.ReactNode }) {
  return <ReaderShell>{children}</ReaderShell>;
}
