/** Carries a PDF dropped on another page to the worksheet fixer at /fix. It stays in this tab's memory: nothing is uploaded. */
let waiting: File | null = null;

export const isPdf = (f: File) => f.type === "application/pdf" || /\.pdf$/i.test(f.name);
export function leaveFile(f: File) {
  waiting = f;
}
export function takeFile(): File | null {
  const f = waiting;
  waiting = null;
  return f;
}

/** "Hear a fixed worksheet" on the home page: the fixer opens on the sample, playing. */
let sample = false;
export function leaveSample() {
  sample = true;
}
export function takeSample(): boolean {
  const asked = sample;
  sample = false;
  return asked;
}
