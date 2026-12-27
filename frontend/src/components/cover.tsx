"use client";

import { useState } from "react";
import type { Book } from "@/lib/types";

const CLOTHS = [
  ["#1f3f4a", "#e9dfc8"],
  ["#7a2e2a", "#f3e3cf"],
  ["#2f4a35", "#ece4c9"],
  ["#37325c", "#e8e0ee"],
  ["#8a5a1c", "#fbf0d9"],
  ["#4a2540", "#f1dfe6"],
];

function clothFor(key: string) {
  let sum = 0;
  for (const char of key) sum = (sum * 31 + char.charCodeAt(0)) >>> 0;
  return CLOTHS[sum % CLOTHS.length];
}

/** The real cover when a catalogue has one, over a plain cloth binding that
    shows while the picture loads or when there is none. */
export function Cover({
  book,
  className = "",
}: {
  book: Pick<Book, "title" | "author" | "cover_url" | "key">;
  className?: string;
}) {
  const [state, setState] = useState<"loading" | "shown" | "none">("loading");
  const [cloth, foil] = clothFor(book.key);
  return (
    <div
      className={`@container relative aspect-[2/3] overflow-hidden rounded-r-[4px] rounded-l-[2px] shadow-[0_10px_24px_-10px_rgb(20_8_15/0.55)] ${className}`}
      style={{ background: cloth, color: foil }}
      role="img"
      aria-label={`Cover of ${book.title} by ${book.author}`}
    >
      <div className="absolute inset-[6%] flex flex-col justify-between border border-current/50 p-[8%]">
        <span className="line-clamp-5 font-display text-[clamp(0.5rem,12.5cqw,1.9rem)] leading-[1.05]">
          {book.title}
        </span>
        <span className="line-clamp-2 font-ui text-[clamp(0.4rem,7cqw,0.95rem)] leading-tight">
          {book.author}
        </span>
      </div>
      {book.cover_url && state !== "none" && (
        // Covers come from library catalogues, so next/image would add cost and no benefit.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={book.cover_url}
          alt=""
          className={`absolute inset-0 size-full object-cover transition-opacity duration-500 ${state === "shown" ? "" : "opacity-0"}`}
          referrerPolicy="no-referrer"
          onError={() => setState("none")}
          // Open Library answers a missing cover with a 1x1 image.
          onLoad={(e) => setState(e.currentTarget.naturalWidth < 10 ? "none" : "shown")}
        />
      )}
      <span className="absolute inset-y-0 left-0 w-[5%] bg-linear-to-r from-black/25 to-transparent" />
    </div>
  );
}
