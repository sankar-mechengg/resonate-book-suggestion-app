"use client";

import { useState } from "react";

// Written for this page as illustrations; the plots are those of the real books.
const PAIRS = [
  {
    tab: "I moved away",
    yours:
      "I moved cities in March. I love it here, and I cry on Sundays. When I went back, home had carried on without me.",
    title: "Brooklyn",
    author: "Colm Tóibín",
    theirs:
      "Eilis Lacey leaves her small Irish town for a job in New York. Letters from home undo her. Then she goes back, and has to work out which life is hers.",
    echo: "Homesick for two places at once",
  },
  {
    tab: "I gave work everything",
    yours:
      "Twenty years of being the reliable one. Last week someone asked what I do for myself and I had no answer.",
    title: "The Remains of the Day",
    author: "Kazuo Ishiguro",
    theirs:
      "Stevens, a butler proud of his dignity, takes a rare holiday. Mile by mile, he lets himself look at what a lifetime of duty left out.",
    echo: "Asking late what it was all for",
  },
  {
    tab: "Everyone wants more for me",
    yours:
      "I like my small job and my quiet evenings. My family talks about me as if I were a problem to solve.",
    title: "Convenience Store Woman",
    author: "Sayaka Murata",
    theirs:
      "Keiko has worked happily in the same shop for eighteen years. Everyone around her is certain that something must be wrong.",
    echo: "Content, and told not to be",
  },
];

export function OpenBook() {
  const [open, setOpen] = useState(0);
  const pair = PAIRS[open];
  return (
    <div>
      <div className="relative">
        {/* The block of pages underneath */}
        <div className="absolute inset-x-1 -bottom-2 h-6 rounded-[3px] bg-[#cfc4b2]" aria-hidden />
        <div className="absolute inset-x-0.5 -bottom-1 h-6 rounded-[3px] bg-[#e2d9c9]" aria-hidden />
        <div className="lit spread relative shadow-[0_30px_60px_-20px_rgb(10_2_7/0.7)]">
          <div className="verso flex min-h-56 flex-col border-line p-6 max-sm:border-b sm:min-h-[23rem] sm:p-8">
            <p className="ui text-soft">Your life</p>
            <p key={open} className="pencil settle mt-4 text-[1.375rem] leading-[1.45] sm:mt-8">
              {pair.yours}
            </p>
          </div>
          <div className="recto flex min-h-64 flex-col p-6 sm:min-h-[23rem] sm:p-8">
            <p className="ui text-soft">Their story</p>
            <div key={open} className="settle flex grow flex-col">
              <p className="mt-4 text-[1.25rem] leading-[1.5] sm:mt-8">{pair.theirs}</p>
              <p className="mt-auto pt-6">
                <span className="block font-display text-2xl leading-tight">{pair.title}</span>
                <span className="ui text-soft">{pair.author}</span>
              </p>
            </div>
          </div>
        </div>
      </div>
      <p className="mt-8 text-center text-lg text-on-cloth" aria-live="polite">
        {pair.echo}
      </p>
      <div className="mt-4 flex flex-wrap justify-center gap-2" role="group" aria-label="Examples">
        {PAIRS.map((p, i) => (
          <button
            key={p.tab}
            type="button"
            onClick={() => setOpen(i)}
            aria-pressed={i === open}
            className="btn btn-small min-h-11 border-on-cloth-soft/40 text-on-cloth aria-pressed:bg-on-cloth aria-pressed:text-[#3f142a]"
          >
            {p.tab}
          </button>
        ))}
      </div>
    </div>
  );
}
