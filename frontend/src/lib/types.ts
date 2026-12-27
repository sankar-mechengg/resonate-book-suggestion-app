export type Remaining = { messages: number; searches: number; swaps: number };

export type Me = {
  name: string;
  email: string;
  must_change_password: boolean;
  remaining: Remaining;
};

export type Status = { demo: boolean; ai_ready: boolean; signup_open: boolean };

export type Intake = {
  life_stage: string;
  happening: string[];
  feelings: string[];
  hopes: string[];
  book_kind: string;
  note: string;
};

export type Message = {
  id: number;
  role: "user" | "assistant";
  content: string;
  quick_replies: string[];
  created_at: number;
};

export type Conversation = {
  id: string;
  title: string;
  intake: Intake;
  ready: boolean;
  can_search: boolean;
  is_full: boolean;
  support_state: "none" | "active" | "acknowledged";
  created_at: number;
  messages: Message[];
  latest_set: { id: string; status: "running" | "done" | "failed" } | null;
};

export type ConversationSummary = {
  id: string;
  title: string;
  updated_at: number;
  set_id: string | null;
  books: Pick<Book, "title" | "author" | "cover_url" | "key">[];
};

export type Book = {
  key: string;
  title: string;
  author: string;
  year: number | null;
  kind: string;
  main_character: string;
  about: string;
  relevance: string;
  why_now: string;
  parallels: { theme: string; yours: string; theirs: string }[];
  scores: { events: number; feelings: number; character: number };
  match: number;
  heaviness: number;
  content_note: string;
  sources: { title: string; url: string }[];
  cover_url: string | null;
  catalogue_url: string | null;
  verified: boolean;
};

export type SetBook = Book & { id: string; saved: boolean };

export type BookSet = {
  id: string;
  conversation_id: string;
  title: string;
  status: "running" | "done" | "failed";
  stage: string;
  error: string | null;
  portrait: string | null;
  feedback: string | null;
  is_demo: boolean;
  created_at: number;
  books: SetBook[];
  swap: { book_id: string; status: "running" | "done" | "failed"; error: string | null } | null;
  share_token: string | null;
};

export type SharedBook = Pick<
  Book,
  "key" | "title" | "author" | "year" | "kind" | "about" | "cover_url" | "catalogue_url"
>;

export type ShelfStatus = "want" | "reading" | "finished";
export type ShelfItem = { id: string; status: ShelfStatus; created_at: number; book: Book };
