// Which voice reads aloud. The one place that picks it, for the home page and for the page player.

export const VOICES_WAIT_MS = 1000;
export const VOICES_CHECK_MS = 50;

export function speechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

/** Browsers hand over the list of voices a moment after they are first asked, so ask as soon as the page opens. */
export function askForVoices() {
  if (speechSupported()) window.speechSynthesis.getVoices();
}

/** True while the browser still has not handed over its list. */
export const voicesPending = () => !window.speechSynthesis.getVoices().length;

/** Only a voice that lives on this device. Some browsers also list voices that send the words to a server, and a
 *  worksheet never leaves this computer, so those are never used: with no local voice the words light up in silence. */
export function pickVoice(): SpeechSynthesisVoice | null {
  const local = window.speechSynthesis.getVoices().filter((v) => v.localService && v.lang?.toLowerCase().startsWith("en"));
  return local.find((v) => v.lang === "en-US") || local[0] || null;
}
