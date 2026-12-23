export type ExpertItem = {
  /** Name only with written permission to quote; otherwise a role with no name. */
  who: string;
  said: string;
  changed: string;
};

export type ExpertData = { items: ExpertItem[] };

/** Hidden until data/experts.json has real content. */
export function ExpertNotes({ data }: { data: ExpertData }) {
  const items = data.items.filter((i) => i.who.trim() && i.said.trim());
  if (items.length === 0) return null;
  return (
    <section aria-labelledby="experts-h" className="mt-16 max-w-[66ch]" data-testid="experts">
      <h2 id="experts-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">
        What experts told me, and what I changed
      </h2>
      <p className="mt-3 text-[var(--ink-2)]">One person’s advice, shared without their name. It is not an endorsement.</p>
      <ul className="mt-6 space-y-6">
        {items.map((item) => (
          <li key={item.who + item.said} className="surface">
            <p className="font-medium">{item.who}</p>
            <p className="mt-2">{item.said}</p>
            {item.changed && <p className="mt-2 text-[var(--ink-2)]">What I changed: {item.changed}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
