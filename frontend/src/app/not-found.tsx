import Link from "next/link";
import { Wordmark } from "@/components/brand";

export default function NotFound() {
  return (
    <main className="wrap flex max-w-[44rem] grow flex-col justify-center py-16">
      <Wordmark />
      <h1 className="mt-10 text-[clamp(2.5rem,7vw,4rem)]">This page is missing from the book</h1>
      <p className="mt-4 text-xl text-soft">The link may be old, or mistyped.</p>
      <Link href="/" className="btn btn-main mt-8 self-start">Go to the first page</Link>
    </main>
  );
}
