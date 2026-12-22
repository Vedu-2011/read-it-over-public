import Link from "next/link";
import { HearIt } from "@/components/HearIt";

export default function Home() {
  return (
    <main id="main" className="mx-auto max-w-6xl px-5 pt-10 sm:px-8 sm:pt-14">
      <h1 className="font-display max-w-[24ch] text-[clamp(2.1rem,4.2vw,3.9rem)] font-extrabold">
        Makes a math worksheet say “four over four”{" "}
        <span className="text-[var(--ink-2)]">to a student who can’t see it.</span>
      </h1>
      <HearIt />
      <section aria-labelledby="fix-heading" className="mt-16 flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="fix-heading" className="font-display text-[clamp(1.8rem,3.6vw,2.8rem)] font-extrabold">
            Have a worksheet like this?
          </h2>
          <p className="mt-2 max-w-[52ch] text-[var(--ink-2)]">
            Drop in the PDF. You get the same pages back, with every fraction spoken the way it’s written.
          </p>
        </div>
        <Link href="/fix/" className="btn btn-cobalt shrink-0 px-7 text-[1.2rem]" data-testid="fix-cta">
          Fix my worksheet
        </Link>
      </section>
    </main>
  );
}
