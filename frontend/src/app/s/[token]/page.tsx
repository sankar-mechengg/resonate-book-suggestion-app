import type { Metadata } from "next";
import { SharedList } from "./shared-list";

export const metadata: Metadata = {
  title: "A shared list of books",
  robots: { index: false },
};

export default async function SharedPage({ params }: PageProps<"/s/[token]">) {
  return <SharedList token={(await params).token} />;
}
