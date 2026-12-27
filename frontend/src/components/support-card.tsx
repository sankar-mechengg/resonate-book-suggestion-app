"use client";

import { Phone } from "lucide-react";

const LINES = [
  { where: "India", name: "Tele-MANAS, free, any hour, many languages", call: "14416" },
  { where: "India, emergency", name: "Police, ambulance, fire", call: "112" },
  { where: "UK and Ireland", name: "Samaritans, free, any hour", call: "116 123" },
  { where: "USA", name: "988 Lifeline, call or text, any hour", call: "988" },
];

export function SupportCard({ onContinue, busy }: { onContinue: () => void; busy: boolean }) {
  return (
    <section
      aria-labelledby="support-title"
      className="settle rounded-[3px] border-2 border-pencil bg-leaf p-5 sm:p-7"
    >
      <h2 id="support-title" className="scroll-mt-28 text-[1.75rem]">
        Please talk to someone now
      </h2>
      <p className="mt-2">
        These are real people who listen, whatever you are feeling. If you are in immediate danger,
        call your local emergency number.
      </p>
      <ul className="mt-5 border-t border-line">
        {LINES.map((line) => (
          <li key={line.call} className="border-b border-line">
            <a
              href={`tel:${line.call.replace(/\s/g, "")}`}
              className="flex min-h-14 items-center justify-between gap-4 py-2.5"
            >
              <span className="ui">
                <strong className="block font-semibold">{line.where}</strong>
                <span className="text-soft">{line.name}</span>
              </span>
              <span className="flex shrink-0 items-center gap-2 font-ui text-lg font-semibold text-pencil">
                <Phone className="size-4" aria-hidden />
                {line.call}
              </span>
            </a>
          </li>
        ))}
      </ul>
      <p className="mt-4">
        Anywhere else, or to text or chat instead:{" "}
        <a className="link font-semibold text-pencil" href="https://findahelpline.com" target="_blank" rel="noreferrer">
          findahelpline.com
        </a>
      </p>
      <button type="button" className="btn btn-line mt-6" onClick={onContinue} disabled={busy}>
        I have seen this, let me carry on
      </button>
    </section>
  );
}
