// The toolbar popup. activeTab lets it see the current tab's address only after you click the toolbar button.
import { looksLikePdfUrl } from "./util.js";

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
} else if (/^file:/i.test(url)) {
  where.textContent = "Chrome doesn't let extensions open files from this computer by their address. Choose the file instead.";
} else {
  where.textContent = "This tab isn't a PDF. Right-click a PDF link and pick “Fix and hear this PDF”, or choose a file.";
}
