import type { Metadata } from "next";
import { Talk } from "./talk";

export const metadata: Metadata = { title: "Conversation" };

export default async function ConversationPage({ params }: PageProps<"/c/[id]">) {
  return <Talk id={(await params).id} />;
}
