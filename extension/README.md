# Read It Over — Chrome extension (not published)

Fix and hear a math worksheet PDF where you already are: on a PDF tab (toolbar button) or a PDF link (right-click,
"Fix and hear this PDF"). It runs the same Python engine as the website, inside the extension. Nothing is uploaded,
and the fix page shows a network check after every run.

- Build: `npm install && npm run build` → load `extension/dist` at chrome://extensions (Developer mode → Load unpacked).
- Test: `npm test` (builds, then loads the extension in Chromium and fixes the New York page).
- Permissions: `activeTab` (see the current tab's address after you click the button) and `contextMenus`.
  Websites without CORS ask for each download through `optional_host_permissions`, and the access is given back after it (src/site-ok.js); nothing is granted at install.
- No remote code (Manifest V3): Pyodide 314.0.8, pypdf 7.4.2, pdf.js and the engine (web/public/engine, synced from
  branch `next`) are copied into dist/ by scripts/build.mjs. CSP allows only 'self' plus 'wasm-unsafe-eval' for Python.
- Files on this computer: Chrome blocks extensions from fetching file:// addresses unless you allow it, so use "Choose a PDF".
