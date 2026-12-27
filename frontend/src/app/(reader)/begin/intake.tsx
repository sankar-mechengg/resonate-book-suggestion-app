"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ErrorNote, Hum } from "@/components/brand";
import { api, errorText } from "@/lib/api";
import type { Conversation, Intake } from "@/lib/types";

type ListKey = "happening" | "feelings" | "hopes";

const STAGES = [
  "Still studying",
  "Finding my feet",
  "Building a career",
  "Raising a family",
  "Starting over",
  "In my later chapters",
];
const LISTS: Record<ListKey, { max: number; options: string[] }> = {
  happening: {
    max: 4,
    options: [
      "Moving somewhere new",
      "A change at work or study",
      "A breakup or divorce",
      "Losing someone",
      "Falling in love",
      "Becoming a parent",
      "Illness, mine or someone's",
      "Caring for someone",
      "Family tension",
      "Chasing something big",
      "Feeling stuck",
      "Nothing dramatic, just drifting",
    ],
  },
  feelings: {
    max: 4,
    options: [
      "Lonely",
      "Hopeful",
      "Anxious",
      "Grieving",
      "Restless",
      "Numb",
      "Excited",
      "Overwhelmed",
      "Guilty",
      "Angry",
      "Content",
      "Unsure who I am",
    ],
  },
  hopes: {
    max: 3,
    options: [
      "To feel less alone",
      "Courage",
      "Hope",
      "To make sense of it",
      "A good cry",
      "To laugh",
      "Some distance from it",
    ],
  },
};
const KINDS = ["Novels", "True stories and memoirs", "Thoughtful non-fiction", "Anything good"];

const STEPS = [
  { title: "Where are you in life?", hint: "Pick the closest one." },
  { title: "What is happening right now?", hint: "Pick up to four." },
  { title: "What does it feel like?", hint: "Pick up to four. They are allowed to disagree." },
  { title: "What do you want from a book?", hint: "Pick up to three." },
];

const EMPTY: Intake = {
  life_stage: "",
  happening: [],
  feelings: [],
  hopes: [],
  book_kind: "",
  note: "",
};

export function IntakeForm() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);

  useEffect(() => {
    if (moved.current) heading.current?.focus();
  }, [step]);

  function go(to: number) {
    moved.current = true;
    setStep(to);
    window.scrollTo({ top: 0 });
  }

  function toggle(key: ListKey, option: string) {
    setAnswers((a) => ({
      ...a,
      [key]: a[key].includes(option) ? a[key].filter((x) => x !== option) : [...a[key], option],
    }));
  }

  const complete = [
    !!answers.life_stage,
    answers.happening.length > 0,
    answers.feelings.length > 0,
    answers.hopes.length > 0 && !!answers.book_kind,
  ][step];
  const last = step === STEPS.length - 1;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!complete || busy) return;
    if (!last) return go(step + 1);
    setBusy(true);
    setError("");
    try {
      const conversation = await api<Conversation>("/conversations", "POST", answers);
      router.push(`/c/${conversation.id}`);
    } catch (reason) {
      setError(errorText(reason));
      setBusy(false);
    }
  }

  const listKey = (["", "happening", "feelings", "hopes"] as const)[step];

  return (
    <main className="wrap max-w-[56rem] grow py-10 sm:py-16">
      <div
        className="flex gap-1.5"
        role="progressbar"
        aria-label="Opening questions"
        aria-valuemin={1}
        aria-valuemax={4}
        aria-valuenow={step + 1}
      >
        {STEPS.map((s, i) => (
          <span key={s.title} className={`h-1 flex-1 rounded ${i <= step ? "bg-pencil" : "bg-line"}`} />
        ))}
      </div>

      <form onSubmit={submit} className="mt-10">
        <div key={step} className="settle">
          <h1 ref={heading} tabIndex={-1} className="text-[clamp(2.25rem,6vw,3.5rem)] outline-none">
            {STEPS[step].title}
          </h1>
          <p className="mt-3 text-soft">{STEPS[step].hint}</p>

          <fieldset className="mt-8">
            <legend className="sr-only">{STEPS[step].title}</legend>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {step === 0
                ? STAGES.map((option) => (
                    <label key={option} className="choice">
                      <input
                        type="radio"
                        name="stage"
                        className="sr-only"
                        checked={answers.life_stage === option}
                        onChange={() => setAnswers({ ...answers, life_stage: option })}
                      />
                      {option}
                    </label>
                  ))
                : listKey &&
                  LISTS[listKey].options.map((option) => {
                    const checked = answers[listKey].includes(option);
                    return (
                      <label key={option} className="choice">
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={checked}
                          disabled={!checked && answers[listKey].length >= LISTS[listKey].max}
                          onChange={() => toggle(listKey, option)}
                        />
                        {option}
                      </label>
                    );
                  })}
            </div>
          </fieldset>

          {last && (
            <>
              <fieldset className="mt-10">
                <legend className="mb-4 font-display text-2xl">What do you like to read?</legend>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {KINDS.map((kind) => (
                    <label key={kind} className="choice">
                      <input
                        type="radio"
                        name="kind"
                        className="sr-only"
                        checked={answers.book_kind === kind}
                        onChange={() => setAnswers({ ...answers, book_kind: kind })}
                      />
                      {kind}
                    </label>
                  ))}
                </div>
              </fieldset>
              <div className="mt-10">
                <label htmlFor="note" className="mb-3 block font-display text-2xl">
                  Anything else, in your own words?
                </label>
                <textarea
                  id="note"
                  rows={3}
                  maxLength={1500}
                  className="field pencil !font-text !text-lg"
                  placeholder="You can leave this empty and talk it through next."
                  value={answers.note}
                  onChange={(e) => setAnswers({ ...answers, note: e.target.value })}
                />
              </div>
            </>
          )}
        </div>

        <div className="mt-10 flex flex-wrap items-center gap-3">
          {step > 0 && (
            <button type="button" className="btn btn-line" onClick={() => go(step - 1)} disabled={busy}>
              Back
            </button>
          )}
          <button className="btn btn-main" disabled={!complete || busy}>
            {last ? "Start talking" : "Continue"}
          </button>
          {busy && <Hum label="Reading your answers" />}
        </div>
        {error && (
          <div className="mt-5">
            <ErrorNote>{error}</ErrorNote>
          </div>
        )}
      </form>
    </main>
  );
}
