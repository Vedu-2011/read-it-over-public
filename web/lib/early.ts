/** A press that comes before the page's code has loaded (a slow line) is kept, not lost. This runs as plain script in the
 *  page's head: it remembers the press, and the fixer picks it up as soon as it is there. Buttons say what they are with
 *  data-early: "sample" is played back later, "choose" opens the file window at once. */
export const KEEP_EARLY_PRESSES = `(function(){var d=document;function press(e){var b=e.target&&e.target.closest&&e.target.closest("[data-early]");if(!b)return;if(b.getAttribute("data-early")==="sample"){window.__rioEarly=true;d.documentElement.setAttribute("data-early-sample","")}else{var i=d.querySelector('[data-testid="file-input"]');if(i)i.click()}}d.addEventListener("click",press,true);window.__rioReady=function(){d.removeEventListener("click",press,true)}})()`;

interface EarlyWindow extends Window {
  __rioEarly?: boolean;
  __rioReady?: () => void;
}

/** The fixer is here and hears its own presses from now on. True = the sample was pressed before that. */
export function takeEarlySample(): boolean {
  const w = window as EarlyWindow;
  w.__rioReady?.();
  const asked = !!w.__rioEarly;
  w.__rioEarly = false;
  document.documentElement.removeAttribute("data-early-sample");
  return asked;
}
