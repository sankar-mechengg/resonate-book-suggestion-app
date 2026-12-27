import type { Metadata } from "next";
import { Books } from "./books";

export const metadata: Metadata = { title: "Your five books" };

export default async function BooksPage({ params }: PageProps<"/books/[id]">) {
  return <Books id={(await params).id} />;
}
