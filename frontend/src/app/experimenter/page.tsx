import type { Metadata } from "next";
import { Console } from "./console";

export const metadata: Metadata = { title: "Experimenter console", robots: { index: false } };

export default function ExperimenterPage() {
  return <Console />;
}
