// A stand-in for the browser's voice that makes no sound. A headless browser still speaks through the computer's real
// speakers, so whenever a robot drives a page (tests, screenshots, recordings) the page gets this instead.
// It keeps what it was asked to say in window.__spoken and sends start, word and end events on a clock.
// A real visitor's browser never gets it: see SILENT_WHEN_ROBOT below and app/layout.tsx.

export interface SilentVoiceOptions {
  /** "quick" for tests, "calm" for recordings (about as fast as a person reads aloud) */
  pace?: "quick" | "calm";
  /** false: the only voice on offer is one that sends the words to a server */
  onDevice?: boolean;
}

/** Runs inside the page, before its own scripts. It is sent there as text, so it may not use anything from outside itself. */
export function silentVoice(options?: SilentVoiceOptions) {
  const calm = options?.pace === "calm";
  const START_MS = calm ? 40 : 10;
  const MS_PER_WORD = calm ? 95 : 60;
  const MS_PER_CHAR = calm ? 52 : 0;
  const spoken: string[] = [];
  let queue: SpeechSynthesisUtterance[] = [];
  let timers: ReturnType<typeof setTimeout>[] = [];
  const later = (fn: () => void, ms: number) => timers.push(setTimeout(fn, ms));

  // says the first line in the queue, then the next one, like the real voice does
  const sayNext = () => {
    const u = queue[0];
    if (!u) return;
    let t = START_MS;
    later(() => u.onstart?.(new Event("start") as SpeechSynthesisEvent), t);
    for (const m of u.text.matchAll(/\S+/g)) {
      const word = Object.assign(new Event("boundary"), { name: "word", charIndex: m.index, charLength: m[0].length });
      later(() => u.onboundary?.(word as unknown as SpeechSynthesisEvent), t + 5);
      t += MS_PER_WORD + m[0].length * MS_PER_CHAR;
    }
    later(() => {
      queue.shift();
      timers = [];
      sayNext(); // first, so that a line's end handler can still cancel what comes after it
      u.onend?.(new Event("end") as SpeechSynthesisEvent);
    }, t + 20);
  };

  const voice = { name: "Silent test voice", lang: "en-US", localService: options?.onDevice !== false, default: true, voiceURI: "silent" };
  const fake = {
    get speaking() { return queue.length > 0; },
    get pending() { return queue.length > 1; },
    paused: false,
    getVoices: () => [voice],
    addEventListener() {},
    removeEventListener() {},
    pause() {},
    resume() {},
    cancel() {
      timers.forEach(clearTimeout);
      timers = [];
      queue = [];
    },
    speak(u: SpeechSynthesisUtterance) {
      if (!u.text) return; // nothing to say (lib/wake-voice.ts)
      spoken.push(u.text);
      queue.push(u);
      if (queue.length === 1) sayNext();
    },
  };
  // the real SpeechSynthesisUtterance refuses a made-up voice
  function SilentUtterance(this: { text: string }, text = "") {
    this.text = text;
  }
  Object.defineProperty(window, "SpeechSynthesisUtterance", { value: SilentUtterance, configurable: true });
  Object.defineProperty(window, "speechSynthesis", { value: fake, configurable: true });
  Object.assign(window, { __spoken: spoken });
}

/** The first script on every page. navigator.webdriver is true only when a program drives the browser.
 *  If a test already put a silent voice in, that one stays. */
export const SILENT_WHEN_ROBOT = `if(navigator.webdriver===true&&!window.__spoken)(${silentVoice.toString()})()`;
