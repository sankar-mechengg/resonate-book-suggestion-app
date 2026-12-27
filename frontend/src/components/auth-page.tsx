import { Mark, ThemeToggle, Wordmark } from "./brand";

export function AuthPage({
  title,
  intro,
  children,
}: {
  title: string;
  intro: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="grid grow lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <aside className="relative hidden overflow-hidden bg-cloth text-on-cloth lg:block">
        <div className="absolute inset-7 border border-on-cloth/30" />
        <div className="relative flex h-full flex-col justify-between p-16">
          <Wordmark />
          <Mark className="absolute top-1/2 left-1/2 w-[62%] -translate-1/2 opacity-90" />
          <p className="max-w-[24ch] font-display text-3xl leading-tight">
            Five books, chosen for the chapter you are in.
          </p>
        </div>
      </aside>
      <div className="flex flex-col">
        <header className="wrap flex h-20 items-center justify-between lg:justify-end">
          <div className="lg:hidden">
            <Wordmark />
          </div>
          <ThemeToggle />
        </header>
        <main className="wrap flex max-w-[34rem] grow flex-col justify-center pb-16">
          <h1 className="text-[2.75rem]">{title}</h1>
          <p className="mt-3 text-soft">{intro}</p>
          {children}
        </main>
      </div>
    </div>
  );
}
