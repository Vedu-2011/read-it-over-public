# Chrome Web Store pack (ready, NOT submitted)

Everything the Chrome Web Store form asks for, written to match the code on branch `extpolish`. Nothing here has been
sent to Google. Submitting needs a Chrome Web Store developer account (a person signs in and pays Google's one-time
sign-up fee) and a public web address for the privacy text below. See "Before submitting".

Pictures: `node extension/scripts/store.mjs` (after `npm run build`) remakes every picture in this folder from the real
built extension.

## Files

| file | what it is | size |
| --- | --- | --- |
| `icon-128.png` | store icon: the 96 px picture with 16 px clear space, as Google asks | 128 x 128 |
| `icons/16.png`, `32.png`, `48.png`, `128.png` | the same picture edge to edge, drawn by `scripts/icon.mjs` (the extension's own icons come from the same code) | as named |
| `1-finish-line.png` | the finish line and "The file said" / "It says now" for the New York sample page | 1280 x 800 |
| `2-every-page.png` | the page map and each piece with its picture, on a whole New York grade 3 test booklet | 1280 x 800 |
| `3-while-reading.png` | the file's own first lines on screen while the math is read | 1280 x 800 |
| `4-first-screen.png` | the first screen once the reader is ready | 1280 x 800 |
| `5-popup.png` | the toolbar popup on a PDF tab, framed with one line of text | 1280 x 800 |

How each picture was made, honestly: 1, 2 and 4 are plain screenshots. In 3 the readings are held back 4 seconds so
the loading screen stays up long enough to photograph; nothing on it is made up. In 5 the popup is opened as a page
and told the active tab is a PDF (`https://example.org/worksheets/grade-3-fractions.pdf`), because a headless browser
can't photograph a real toolbar popup; everything inside the popup is the real one.

## Store listing

**Name:** Read It Over

**Short description** (the manifest's, 121 of 132 characters):
Finds math in a worksheet PDF and writes it in as words, like "four fourths". Runs on this computer; nothing is uploaded.

**Category:** Education · **Language:** English

**Detailed description:**

A worksheet PDF often stores a fraction as two loose numbers, with nothing in the file that says how to read them.
Read It Over finds the math on each page, works out the words for it ("four fourths"), and writes those words into
the PDF itself. You get the fixed PDF back, plus a simple web copy of the text with the math in it.

How to use it:
- On a PDF tab, click the toolbar button and pick "Fix and hear this PDF".
- Or right-click a link to a PDF and pick "Fix and hear this PDF".
- Or open the extension and choose a PDF from your computer, or drop one on the page.

What you see:
- A finish line: how many pieces of math it found and how many now have their words.
- One real line from your file: what the file said next to what it says now, with a button to hear it
  in a voice on your computer.
- Any piece it can't tell gets a card with a picture of that spot, its best guess, and a box to type the words.
- A page map and every piece of math with its picture, page by page.
- A choice of "four fourths" or "four over four", so the file says fractions the way your class does.

What it can't do yet:
- Scanned pages (pictures of text) have no text to read; it tells you so.
- PDFs that already carry their own reading tags: it keeps those tags and adds the math only where that is safe. The rest
  goes in the web copy, which has every piece it could read.
- Password-protected PDFs: open them without the password first.
- One screen reader was tried, by a script: in Preview on a Mac, VoiceOver gave the app's words for all 5 fractions on New York's
  Question 16 page, 4 of 4 pieces on a Census page, and all 21 on a NASA page (that last one with an earlier version). It calls each
  one an image. NVDA and JAWS have not been tried, and no blind person has tried it yet.

Private by design: the reader (Python, running inside the extension) works on your computer. Your PDF is never
uploaded. Once the file is read, the page counts the requests it can see going to websites (normally only the PDF download, or
none for a file you chose) and lists any that went to another address, so you can check. If a website passes the download
on to another address, the page shows the last one, not the ones in between. If that download fails, it can't show either.
Chrome keeps the count and it can be off, and the page says so when there was a download.

## Single purpose

Read It Over writes the math in a worksheet PDF into the file as words.

## Permissions, one reason each

| permission | why |
| --- | --- |
| `activeTab` | When you click the toolbar button, the popup reads the current tab's address once to see whether it is a PDF, so it can offer "Fix and hear this PDF" for that file. It doesn't read the page. After you use the button or the right-click item, Chrome also lets the extension download from the site in that tab without asking, until the tab leaves that site or closes. It still only downloads the PDF you picked. |
| `contextMenus` | Adds "Fix and hear this PDF" to the right-click menu on links to .pdf files. |
| optional host access (`https://*/*`, `http://*/*`), asked one site at a time | Only when a site won't let the extension download a PDF you picked, or only lets it because of another tab's OK. The page then asks for that one site only, with its own button, and Chrome shows its own box after it. Chrome may skip its box for a site allowed before; the page's button always comes first. The access is given back when the download is over (by the last tab, if two use the same site at once), or the next time the extension opens if its tab was closed too early. The page tries the download once before it asks. If it has to ask, it hasn't read the file, and if you say no it doesn't. You can still choose the file yourself. Nothing is asked at install. |
| `'wasm-unsafe-eval'` in the content security policy | The reader is Python compiled to WebAssembly (Pyodide). Chrome needs this line to run any WebAssembly in an extension page. All of it is packed inside the extension. |

**Remote code:** No. Every script, the WebAssembly reader, its Python packages (pypdf, numpy), the PDF library
(pdf.js) and the fonts are packed inside the extension. It loads no code from the internet.

## Data use (the form's checkboxes)

Collects none of the listed kinds of user data: no personal details, no health, financial or login details, no
messages, no location, no browsing history, no user activity, and no website content is sent anywhere.
- I do not sell or transfer user data to third parties.
- I do not use or transfer user data for purposes unrelated to the single purpose.
- I do not use or transfer user data to decide creditworthiness or for lending.

## Privacy text (to be put at a public address before submitting)

The site's `/privacy/` page says the same things in its part "The Chrome extension". Once the site is live, that address works for the form.

Read It Over: privacy

Read It Over works on your computer. It has no account, no server of its own, no analytics and no ads.

- Your PDF stays on your computer. The extension reads it and writes the fixed copy inside your browser. It never
  uploads the file or anything in it.
- When you ask it to fix a PDF from a link, it downloads that one file from the site that hosts it. It sends no
  cookies or sign-ins with that download. If Chrome won't let it see the file, or only lets it because of another tab's
  OK, it asks for your OK for that one site. After your yes it downloads the file again, and gives the OK back when the download is over. If two of its tabs use that site at once, the last one gives it back.
  Chrome asks too, but it may skip that for a site you said yes to before. If you close the tab too early, the extension
  gives the OK back the next time you open it. If that site passes the download on to another one, that one sees the request too.
  A website can also see that this extension asked for the file.
- After you use the toolbar button or the right-click item, Chrome also lets the extension
  download from the site in that tab without asking, until the tab leaves that site or closes. It still only downloads the PDF you picked.
- The fixed PDF and the web copy are saved only where you save them. Chrome keeps its own list of downloads, with their names.
- "Hear this line" uses a voice that runs on your computer. If Chrome has no such English voice, nothing is spoken
  and the words are shown instead.
- It stores nothing between visits: no list of files, no settings, no cookies. The link you pick is part of the address of the
  tab it opens, so Chrome can keep it in your browser history. That tab opens in a normal window, even if you let the
  extension work in Incognito and picked the link there.
- Once a file is read, the page counts the requests it can see going to websites and lists any that wasn't the PDF download. If a
  website passes the download on, the page shows the last address, not the ones in between. If that download fails, it can't show either.
  Chrome keeps the count and it can be off, and the page says so when there was a download.

Questions: [contact address to be added by the owner before submitting]

## Before submitting (needs a person)

1. A Chrome Web Store developer account, signed in by the owner (Google charges a one-time sign-up fee).
2. A public web address for the privacy text above, and a contact address for its last line.
3. Upload `release/read-it-over-extension.zip` from `npm run zip`, the icon and the five pictures, and paste the text
   above. A small promo tile (440 x 280) is optional and not made yet.
