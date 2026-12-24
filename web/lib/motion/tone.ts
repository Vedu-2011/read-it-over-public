/** What is behind the header and the screen edges right now. Each scene reports its own tone; leaving one scene can
 *  never switch off the tone of the next. night/cobalt: light header, no edge glow. flat: no edge glow. */
export type Tone = "night" | "cobalt" | "flat";
const CLASSES: Record<Tone, string[]> = { night: ["on-dark"], cobalt: ["on-dark", "on-cobalt"], flat: ["on-flat"] };
const ALL = ["on-dark", "on-cobalt", "on-flat"];
const claims = new Map<object, Tone>();

export function setTone(owner: object, tone: Tone | null) {
  if ((claims.get(owner) ?? null) === tone) return;
  claims.delete(owner); // the newest claim goes last and wins
  if (tone) claims.set(owner, tone);
  const now = [...claims.values()].at(-1);
  const want = now ? CLASSES[now] : [];
  ALL.forEach((c) => document.documentElement.classList.toggle(c, want.includes(c)));
}
