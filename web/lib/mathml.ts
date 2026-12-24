// Only lets through the plain MathML the engine writes (engine/mathml.py). Anything else (scripts, links, styles,
// attributes) makes it return null, and the page shows the spoken words instead.
const ALLOWED = new Set(["math", "mrow", "mfrac", "mn", "mi", "mo", "msup", "msub", "msqrt", "mroot", "mtext", "mspace"]);
const ALLOWED_ATTR = /^\s*(?:(?:xmlns="http:\/\/www\.w3\.org\/1998\/Math\/MathML"|display="(?:block|inline)")\s*)*$/;

export function safeMathml(src: string | null | undefined): string | null {
  if (!src || typeof src !== "string") return null;
  const s = src.trim();
  if (!s.startsWith("<math") || !s.endsWith("</math>")) return null;
  const tag = /<(\/?)([a-zA-Z][\w:-]*)([^<>]*)>/g;
  let last = 0;
  const stack: string[] = [];
  let m: RegExpExecArray | null;
  while ((m = tag.exec(s))) {
    const between = s.slice(last, m.index);
    if (/[<>]/.test(between)) return null;
    last = tag.lastIndex;
    const [, close, name, attrs] = m;
    if (!ALLOWED.has(name)) return null;
    if (close) {
      if (attrs.trim() || stack.pop() !== name) return null;
      continue;
    }
    const selfClosing = attrs.trimEnd().endsWith("/");
    const cleanAttrs = selfClosing ? attrs.trimEnd().slice(0, -1) : attrs;
    if (!ALLOWED_ATTR.test(cleanAttrs)) return null;
    if (!selfClosing) stack.push(name);
  }
  if (stack.length || /[<>]/.test(s.slice(last))) return null;
  return s;
}
