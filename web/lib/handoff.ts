/** Carries a PDF dropped on another page to the worksheet fixer at /fix. It stays in this tab's memory: nothing is uploaded. */
let waiting: File | null = null;
let sample = false;

export const isPdf = (f: File) => f.type === "application/pdf" || /\.pdf$/i.test(f.name);
export function leaveFile(f: File) {
  waiting = f;
  sample = false; // the last thing asked for wins
}
export function takeFile(): File | null {
  const f = waiting;
  waiting = null;
  return f;
}

/** "Hear a fixed worksheet" on the home page: the fixer opens on the sample, playing. */
export function leaveSample() {
  sample = true;
  waiting = null;
}
export function takeSample(): boolean {
  const asked = sample;
  sample = false;
  return asked;
}
