import type { Metadata } from "next";
import { Shelf } from "./shelf";

export const metadata: Metadata = { title: "My shelf" };

export default function ShelfPage() {
  return <Shelf />;
}
