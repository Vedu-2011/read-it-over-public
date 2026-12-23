import type { Page } from "@playwright/test";

/** Replaces the browser's speech engine with a recorder, so tests can check exactly which words would be spoken.
 *  Headless Chromium has no audio, so this checks the text and the word timing events, not the sound. */
export async function stubSpeech(page: Page, onDevice = true) {
  await page.addInitScript((localService) => {
    const spoken: string[] = [];
    (window as unknown as { __spoken: string[] }).__spoken = spoken;
    let current: SpeechSynthesisUtterance | null = null;
    const fake = {
      speaking: false,
      pending: false,
      paused: false,
      // a voice that lives on the device, or (localService false) one that sends the words to a server
      getVoices: () => [{ name: "Test voice", lang: "en-US", localService, default: true, voiceURI: "test" }],
      addEventListener: () => {},
      removeEventListener: () => {},
      cancel() {
        current = null;
      },
      speak(u: SpeechSynthesisUtterance) {
        spoken.push(u.text);
        current = u;
        const words = [...u.text.matchAll(/\S+/g)];
        setTimeout(() => u.onstart?.(new Event("start") as SpeechSynthesisEvent), 10);
        words.forEach((m, i) => {
          setTimeout(() => {
            if (current !== u) return;
            const e = new Event("boundary") as SpeechSynthesisEvent & { charIndex: number; name: string };
            Object.defineProperty(e, "charIndex", { value: m.index });
            Object.defineProperty(e, "name", { value: "word" });
            u.onboundary?.(e);
          }, 30 + i * 60);
        });
        setTimeout(() => {
          if (current === u) u.onend?.(new Event("end") as SpeechSynthesisEvent);
        }, 60 + words.length * 60);
      },
    };
    // the real one refuses a made-up voice
    class FakeUtterance {
      constructor(public text: string) {}
    }
    Object.defineProperty(window, "SpeechSynthesisUtterance", { value: FakeUtterance, configurable: true });
    Object.defineProperty(window, "speechSynthesis", { value: fake, configurable: true });
  }, onDevice);
}

export async function spoken(page: Page): Promise<string[]> {
  return page.evaluate(() => (window as unknown as { __spoken: string[] }).__spoken);
}

/** Presses Tab until the focused element matches, and returns how many presses it took. Fails after `max`. */
export async function tabTo(page: Page, testId: string, max = 30): Promise<number> {
  for (let i = 1; i <= max; i++) {
    await page.keyboard.press("Tab");
    const id = await page.evaluate(() => document.activeElement?.getAttribute("data-testid"));
    if (id === testId) return i;
  }
  throw new Error(`Tab never reached ${testId}`);
}

/** TEST ONLY: marks the first reading the engine returns as "Can't tell", to exercise that UI.
 *  The real New York page has no Can't tell items. This is a SAMPLE, not engine output. */
export async function forceFirstCantTell(page: Page) {
  await page.addInitScript(() => {
    const RealWorker = window.Worker;
    class TestWorker extends RealWorker {
      constructor(url: string | URL, opts?: WorkerOptions) {
        super(url, opts);
        this.addEventListener("message", (e: MessageEvent) => {
          const r = e.data?.result?.readings;
          if (e.data?.type === "done" && Array.isArray(r) && r.length) {
            r[0].status = "cant_tell";
            r[0].why = "low_confidence";
          }
        });
      }
    }
    window.Worker = TestWorker;
  });
}
