import type { Metadata } from "next";
import { IntakeForm } from "./intake";

export const metadata: Metadata = { title: "New conversation" };

export default function Begin() {
  return <IntakeForm />;
}
