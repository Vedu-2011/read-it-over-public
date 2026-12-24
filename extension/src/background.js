// Right-click a PDF link: "Fix and hear this PDF" opens the extension's own fix page for that link.
const MENU_ID = "read-it-over-link";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENU_ID,
    title: "Fix and hear this PDF",
    contexts: ["link"],
    targetUrlPatterns: ["*://*/*.pdf", "*://*/*.pdf?*", "*://*/*.PDF", "*://*/*.PDF?*"],
  });
});

chrome.contextMenus.onClicked.addListener((info) => {
  if (info.menuItemId !== MENU_ID || !info.linkUrl) return;
  chrome.tabs.create({ url: chrome.runtime.getURL("fix.html?src=" + encodeURIComponent(info.linkUrl)) });
});
