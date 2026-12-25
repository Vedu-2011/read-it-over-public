// The toolbar popup. activeTab lets it see the current tab's address only after you click the toolbar button.
import { setButton } from "./icons.js";
import { forgetSites } from "./site-ok.js";
import { looksLikePdfUrl } from "./util.js";

void forgetSites(); // sites left over from a tab closed too early

const where = document.getElementById("where");
const fixTab = document.getElementById("fix-tab");
const choose = document.getElementById("choose");

function open(path) {
  chrome.tabs.create({ url: chrome.runtime.getURL(path) });
  window.close();
}

choose.addEventListener("click", () => open("fix.html"));

const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
const url = tab?.url || "";
if (/^https?:/i.test(url) && looksLikePdfUrl(url)) {
  where.textContent = "This tab is a PDF.";
  fixTab.hidden = false;
  fixTab.addEventListener("click", () => open("fix.html?src=" + encodeURIComponent(url)));
  fixTab.focus();
} else {
  setButton(choose, "btn", "Choose a PDF from this computer", "up"); // the only action, so it is the main one
  where.textContent = /^file:/i.test(url)
    ? "Chrome doesn't let extensions open files from this computer by their address. Choose the file instead."
    : "This tab isn't a PDF. Right-click a PDF link and pick “Fix and hear this PDF”, or choose a file.";
}
// let the final colors land first, then allow fades (same tick would still fade)
requestAnimationFrame(() => requestAnimationFrame(() => { document.body.dataset.ready = ""; }));
