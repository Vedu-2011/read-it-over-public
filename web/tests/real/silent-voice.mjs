// A headless browser still speaks through the computer's real speakers. Every script that opens the page gets this fake
// voice instead: it makes no sound, keeps what it was asked to say in window.__spoken, and sends word events at the
// pace of a calm reader. Usage: await context.addInitScript(silentVoice)
export function silentVoice() {
  const MS_PER_CHAR = 52, MS_PER_WORD = 95, START_MS = 40;
  let timers = [];
  window.__spoken = [];
  window.__firstWords = null;
  window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
  const cancel = () => { timers.forEach(clearTimeout); timers = []; };
  const fake = {
    getVoices: () => [{ name: "Silent test voice", lang: "en-US", localService: true, default: true, voiceURI: "silent" }],
    addEventListener() {}, removeEventListener() {}, pause() {}, resume() {}, cancel,
    speak(u) {
      window.__spoken.push(u.text);
      window.__firstWords ??= performance.now();
      let t = START_MS;
      timers.push(setTimeout(() => u.onstart?.({}), t));
      for (const m of u.text.matchAll(/\S+/g)) {
        timers.push(setTimeout(() => u.onboundary?.({ name: "word", charIndex: m.index }), t + 5));
        t += m[0].length * MS_PER_CHAR + MS_PER_WORD;
      }
      timers.push(setTimeout(() => u.onend?.({}), t));
    },
  };
  Object.defineProperty(window, "speechSynthesis", { value: fake, configurable: true });
}
