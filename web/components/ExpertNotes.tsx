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
    <section aria-labelledby="experts-h" className="note experts" data-testid="experts">
      <h3 id="experts-h">What experts told me, and what I changed</h3>
      <div className="note-body">
      <ul>
        {items.map((item) => (
          <li key={item.who + item.said}>
            <p className="experts-said">{item.said}</p>
            <p className="experts-who">{item.who}</p>
            {item.changed && <p>What I changed: {item.changed}</p>}
          </li>
        ))}
      </ul>
      <p>One person’s advice, shared without their name. It is not an endorsement.</p>
      </div>
    </section>
  );
}
