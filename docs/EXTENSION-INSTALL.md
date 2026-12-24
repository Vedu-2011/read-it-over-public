# Install the Read It Over Chrome extension

Three steps. You need Chrome on a computer. Other Chromium browsers (Edge, Brave) should work too, but I haven't tried them.

### 1. Download `read-it-over-extension.zip` and unzip it

You get one folder, `read-it-over`. Leave it where it is: Chrome loads the extension from that folder.

![The zip unpacks into one folder, read-it-over](extension/install/1-unzip.png)

### 2. Open `chrome://extensions` and turn on Developer mode

Type `chrome://extensions` in the address bar. The Developer mode switch is at the top right.

![chrome://extensions with Developer mode on and the Load unpacked button showing](extension/install/2-developer-mode.png)

### 3. Click Load unpacked and pick the `read-it-over` folder

Read It Over shows up in the list. Pin it from the puzzle-piece menu if you like.

![Read It Over in the list of extensions](extension/install/3-load-unpacked.png)

**Try it:** right-click any link to a PDF and pick **Fix and hear this PDF**, or click the Read It Over button and choose a
PDF from your computer. Everything runs on your computer; your file is never uploaded.

---

For builders: `cd extension && npm ci && npm run zip` makes `extension/release/read-it-over-extension.zip`. The same
files always make the same zip, byte for byte (`tests/zip.spec.ts` checks that, then unzips it into an empty folder and
loads it in a fresh Chromium profile). New stills: `node scripts/install-shots.mjs <unzipped parent folder> <out folder>`.
