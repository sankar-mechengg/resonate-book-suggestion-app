import Link from "next/link";
import { ThemeToggle, Wordmark } from "@/components/brand";
import { OpenBook } from "@/components/open-book";

const STEPS = [
  {
    title: "You talk",
    text: "Answer a few quick questions, then have a short conversation about what is happening, how it feels and what you hope comes next.",
  },
  {
    title: "It searches",
    text: "An AI researcher reads reviews and discussions across the web, looking for main characters in your situation. Each title is checked against library catalogues.",
  },
  {
    title: "You get five books",
    text: "For each one you see what it is about, where it meets your life, and why now is a good time to read it.",
  },
];

export default function Home() {
  return (
    <>
      <div className="bg-cloth text-on-cloth">
        <header className="wrap flex h-20 items-center justify-between gap-4">
          <Wordmark />
          <nav className="flex items-center gap-1 sm:gap-3">
            <ThemeToggle />
            <Link href="/login" className="btn px-3">
              Log in
            </Link>
          </nav>
        </header>
        <main>
          <section className="wrap grid items-center gap-x-14 gap-y-12 pt-8 pb-16 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:pt-14 lg:pb-24">
            <div>
              <h1 className="text-[clamp(2.75rem,6.2vw,4.75rem)]">
                Someone has already written your year.
              </h1>
              <p className="mt-6 max-w-[34rem] text-xl leading-relaxed text-on-cloth-soft">
                Tell Resonate what is going on in your life. It finds five books whose main
                character is living through it too.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-3">
                <Link href="/join" className="btn btn-paper min-h-12 px-6 text-base">
                  Find my five books
                </Link>
                <span className="ui text-on-cloth-soft">You need a secret key to join.</span>
              </div>
            </div>
            <OpenBook />
          </section>
        </main>
      </div>

      <section className="wrap py-16 lg:py-24">
        <h2 className="max-w-[20ch] text-[clamp(2rem,4vw,3.25rem)]">
          From what you say to what to read
        </h2>
        <ol className="mt-10 grid gap-x-10 gap-y-9 md:grid-cols-3">
          {STEPS.map((step) => (
            <li key={step.title} className="border-t border-ink pt-5">
              <h3 className="text-2xl">{step.title}</h3>
              <p className="mt-3 text-soft">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-t border-line bg-shade">
        <div className="wrap grid gap-x-14 gap-y-6 py-14 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:py-20">
          <h2 className="text-[clamp(1.75rem,3vw,2.5rem)]">Before you share something personal</h2>
          <div className="space-y-4">
            <p>
              The person who runs this site can read conversations, to improve how it works. What
              you write is also sent to an AI provider to produce the replies.
            </p>
            <p>
              You can delete a conversation, or your whole account, at any time. Links you share
              show the books only.
            </p>
            <p>
              Resonate suggests books. It is not therapy and it is not for emergencies. If you are
              struggling, <a className="link" href="https://findahelpline.com">findahelpline.com</a>{" "}
              lists free support in your country. In India you can call Tele-MANAS on{" "}
              <a className="link" href="tel:14416">14416</a> at any hour.
            </p>
          </div>
        </div>
      </section>

      <footer className="mt-auto bg-cloth-deep text-on-cloth">
        <div className="wrap flex flex-wrap items-center justify-between gap-6 py-10">
          <Wordmark />
          <nav className="ui flex flex-wrap gap-x-6 gap-y-2 text-on-cloth-soft">
            <Link href="/join" className="py-2 hover:text-on-cloth">Create an account</Link>
            <Link href="/login" className="py-2 hover:text-on-cloth">Log in</Link>
            <Link href="/experimenter" className="py-2 hover:text-on-cloth">Experimenter</Link>
          </nav>
        </div>
      </footer>
    </>
  );
}
