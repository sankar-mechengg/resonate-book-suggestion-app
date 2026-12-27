import type { Metadata } from "next";
import Link from "next/link";
import { AuthPage } from "@/components/auth-page";
import { LogInForm } from "./form";

export const metadata: Metadata = { title: "Log in" };

export default function LogIn() {
  return (
    <AuthPage
      title="Welcome back"
      intro={
        <>
          New here?{" "}
          <Link href="/join" className="link text-ink">
            Create an account
          </Link>
        </>
      }
    >
      <LogInForm />
    </AuthPage>
  );
}
