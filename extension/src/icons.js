// The site's button icons (web/components/Icon.tsx), for the buttons whose words change while the page is open.
const PATHS = { arrow: "M3 9h12M10 4l5 5-5 5", up: "M9 15V3M4 8l5-5 5 5", down: "M9 3v12M4 10l5 5 5-5" };
const SVG = "http://www.w3.org/2000/svg"; // a name for the browser, never an address it opens

/** The round end of a main button. Decoration: the words beside it say what it does. */
function buttonIcon(name) {
  const round = document.createElement("i");
  round.setAttribute("aria-hidden", "true");
  const svg = document.createElementNS(SVG, "svg");
  const path = document.createElementNS(SVG, "path");
  const line = { width: 18, height: 18, viewBox: "0 0 18 18", fill: "none", stroke: "currentColor", "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round" };
  for (const [k, v] of Object.entries(line)) svg.setAttribute(k, v);
  path.setAttribute("d", PATHS[name]);
  svg.append(path);
  round.append(svg);
  return round;
}

/** A button's look, words and icon together, so a change of one never leaves the others behind. */
export function setButton(button, className, words, icon) {
  button.className = className;
  button.replaceChildren(...(icon ? [`${words} `, buttonIcon(icon)] : [words]));
}
