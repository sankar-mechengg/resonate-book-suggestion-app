import type { Metadata } from "next";
import Link from "next/link";
import { AuthPage } from "@/components/auth-page";
import { JoinForm } from "./form";

export const metadata: Metadata = { title: "Create an account" };

export default function Join() {
  return (
    <AuthPage
      title="Create an account"
      intro={
        <>
          Already have one?{" "}
          <Link href="/login" className="link text-ink">
            Log in
          </Link>
        </>
      }
    >
      <JoinForm />
    </AuthPage>
  );
}
