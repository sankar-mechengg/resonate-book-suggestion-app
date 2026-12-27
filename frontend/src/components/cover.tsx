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

/** The real cover when a catalogue has one, otherwise a plain cloth binding. */
export function Cover({
  book,
  className = "",
}: {
  book: Pick<Book, "title" | "author" | "cover_url" | "key">;
  className?: string;
}) {
  const [broken, setBroken] = useState(false);
  const [cloth, foil] = clothFor(book.key);
  const shape = `relative aspect-[2/3] overflow-hidden rounded-r-[4px] rounded-l-[2px] shadow-[0_10px_24px_-10px_rgb(20_8_15/0.55)] ${className}`;

  if (book.cover_url && !broken) {
    return (
      <div className={`${shape} bg-shade`}>
        {/* Covers come from library catalogues, so next/image would add nothing but cost. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={book.cover_url}
          alt={`Cover of ${book.title}`}
          className="size-full object-cover"
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setBroken(true)}
          // Open Library answers a missing cover with a 1x1 image.
          onLoad={(e) => e.currentTarget.naturalWidth < 10 && setBroken(true)}
        />
        <span className="absolute inset-y-0 left-0 w-[5%] bg-linear-to-r from-black/25 to-transparent" />
      </div>
    );
  }
  return (
    <div
      className={`${shape} @container`}
      style={{ background: cloth, color: foil }}
      role="img"
      aria-label={`${book.title} by ${book.author}`}
    >
      <div className="absolute inset-[6%] flex flex-col justify-between border border-current/50 p-[8%]">
        <span className="line-clamp-5 font-display text-[clamp(0.7rem,12.5cqw,1.9rem)] leading-[1.05]">
          {book.title}
        </span>
        <span className="line-clamp-2 font-ui text-[clamp(0.55rem,7cqw,0.95rem)] leading-tight">
          {book.author}
        </span>
      </div>
      <span className="absolute inset-y-0 left-0 w-[5%] bg-black/20" />
    </div>
  );
}
