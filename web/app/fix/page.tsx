import type { Metadata } from "next";
import { FixTool } from "@/components/FixTool";

export const metadata: Metadata = { title: "Fix a worksheet" };

export default function FixPage() {
  return (
    <main id="main" className="mx-auto max-w-5xl px-5 pt-10 sm:px-8 sm:pt-14">
      <h1 className="font-display text-[clamp(2.4rem,5.6vw,4.6rem)] font-extrabold">Fix a worksheet</h1>
      <p className="mt-3 max-w-[58ch] text-[1.15rem] text-[var(--ink-2)]">
        You get the same pages back, looking the same, with each fraction tagged so a screen reader says it the way it’s written.
      </p>
      <FixTool />
    </main>
  );
}
