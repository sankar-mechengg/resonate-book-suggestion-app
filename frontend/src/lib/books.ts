import type { Book } from "./types";

/** Search links, so they work for any book and in any country. */
export function whereToGet(book: Pick<Book, "title" | "author" | "catalogue_url">) {
  const query = encodeURIComponent(`${book.title} ${book.author}`);
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const amazon = /Kolkata|Calcutta/.test(zone) ? "amazon.in" : "amazon.com";
  const links = [
    { name: "Amazon", url: `https://www.${amazon}/s?k=${query}&i=stripbooks` },
    { name: "Goodreads", url: `https://www.goodreads.com/search?q=${query}` },
    { name: "Google Books", url: `https://www.google.com/search?tbm=bks&q=${query}` },
    { name: "Libraries (WorldCat)", url: `https://search.worldcat.org/search?q=${query}` },
  ];
  if (book.catalogue_url?.includes("openlibrary.org")) {
    links.push({ name: "Open Library", url: book.catalogue_url });
  }
  return links;
}

export const HEAVINESS = ["", "Light", "Gentle", "Moving", "Heavy", "Devastating"];

export function formatDate(seconds: number) {
  return new Date(seconds * 1000).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}
