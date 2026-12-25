/* The site's few line icons, drawn in one weight. All of them are decoration: the words beside them say what they do. */
const PATHS = {
  arrow: "M3 9h12M10 4l5 5-5 5",
  back: "M15 9H3M8 4L3 9l5 5",
  check: "M3 9.5l4 4 8-9",
  up: "M9 15V3M4 8l5-5 5 5",
  down: "M9 3v12M4 10l5 5 5-5",
  play: "M6 4v10l8-5z",
} as const;

/** The round end of a main button. */
export function ButtonIcon({ name }: { name: keyof typeof PATHS }) {
  return (
    <i aria-hidden="true">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
        <path d={PATHS[name]} />
      </svg>
    </i>
  );
}

/** The mark: four bars of sound on a blue tile. */
export function Mark() {
  return (
    <span className="mark" aria-hidden="true">
      <svg width="20" height="20" viewBox="0 0 20 20" stroke="#fff" strokeWidth="2.6" strokeLinecap="round">
        <path d="M3 8v4M7.7 4v12M12.4 7v6M17 5.5v9" />
      </svg>
    </span>
  );
}
