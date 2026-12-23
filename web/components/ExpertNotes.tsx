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
    <section aria-labelledby="experts-h" className="experts" data-testid="experts">
      <h2 id="experts-h" className="how-h2">
        What experts told me, and what I changed
      </h2>
      <p className="how-quiet">One person’s advice, shared without their name. It is not an endorsement.</p>
      <ul>
        {items.map((item) => (
          <li key={item.who + item.said}>
            <p className="how-big">{item.said}</p>
            <p className="experts-who">{item.who}</p>
            {item.changed && <p className="how-quiet">What I changed: {item.changed}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
