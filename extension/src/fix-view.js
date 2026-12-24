// Drawing the fix page's results: the finish band, the "Can't tell" cards, the page map and the page-by-page list.
// The words and the look come from the website's player (web/components/player: Finish, Needs, PageMap).
import { guessOf, whyText } from "./site/readings.js";
import { pageList } from "./site/reading.js";
import { drawingNote, markLabel, MAP_KEY, pageMarks, pagesToCheck, statement, them } from "./finish-words.js";
import { spokenBefore, taggedPage, taggedWords, TAGGED_NEED } from "./tagged.js";

const $ = (id) => document.getElementById(id);
const MARK_WHOLE_CHARS = 18; // a piece of math this short never breaks across two lines

export function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "dataset") Object.assign(e.dataset, v);
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids) if (k !== null && k !== undefined && k !== false) e.append(k);
  return e;
}

// ---------- finish band ----------

/** What the finish band says, worked out once so the page and the tests agree. */
export function finishModel(s, count, example, fixError) {
  const webOnly = s.read > 0 && s.inPdf === 0;
  const none = s.found === 0;
  const noPdf = webOnly || !!fixError;
  const check = pagesToCheck(s);
  const say = s.pending && !fixError ? "I'm writing the math into your PDF." : statement(s.found, s.left, count, check.length, noPdf && s.found > 0 && s.left === 0 ? "in the web copy" : "now");
  const showLeft = s.left > 0 || check.length === 0;
  const inWebOnly = !!example && (noPdf || s.tagLeft.some((n) => n.page === example.page) || s.notFixed.some((n) => n.page === example.page));
  return { webOnly, none, noPdf, check, say, showLeft, inWebOnly };
}

function stat(n, words, sep, left, testid) {
  return el("span", { className: "pl-stat", dataset: { ...(left ? { left: "" } : {}), ...(testid ? { testid } : {}) } },
    el("span", { className: "pl-count-n tnum", textContent: String(n) }), ` ${words}`, el("span", { className: "pl-sep", textContent: sep }));
}

export function renderCount(s, m) {
  const parts = [stat(s.found, s.found === 1 ? "piece found" : "pieces found", ","), " ", stat(s.read, "in words", ",")];
  if (m.showLeft) parts.push(" ", stat(s.left, "left for you", m.check.length ? "," : ".", s.left > 0));
  if (m.check.length) parts.push(" ", stat(m.check.length, m.check.length === 1 ? "page to check" : "pages to check", ".", true, "count-check"));
  const count = $("count");
  count.dataset.n = String(2 + Number(m.showLeft) + Number(m.check.length > 0));
  count.replaceChildren(...parts);
}

function sentence(label, parts, now) {
  const p = el("p");
  parts.forEach((part, i) => {
    if (i > 0) p.append(" ");
    p.append(part.math ? el("mark", { textContent: part.text, dataset: part.text.length <= MARK_WHOLE_CHARS ? { short: "" } : {} }) : part.text);
  });
  return el("div", { className: "pl-says", dataset: now ? { now: "", testid: "says-now" } : { testid: "said-before" } }, el("h2", { textContent: label }), p);
}

/** One line of this file both ways. The labels are the home page's, so the two lines are easy to compare. */
export function renderPair(example, inWebOnly) {
  const pair = $("pair");
  pair.hidden = !example;
  if (!example) return pair.replaceChildren();
  pair.setAttribute("aria-label", `One line from page ${example.page}, before and after`);
  pair.replaceChildren(
    sentence("This is what the file says.", example.said, false),
    sentence(inWebOnly ? "This is what the web copy says." : "This is what it should say.", example.says, true),
  );
}

/** The notes under the band: every page I could not fix, said plainly (Finish.tsx, with the tagged words from tagged.js). */
export function notes(s, m) {
  const out = [];
  const someWebOnly = !m.noPdf && s.inPdf > 0 && s.inPdf < s.read;
  if (s.allTagged) out.push(["note-tagged", taggedWords(s.read, s.left)]);
  if (someWebOnly) out.push(["note-partly", `${s.inPdf} of the ${s.read} pieces are in the fixed PDF. The web copy has all ${s.read}.`]);
  if (s.spoken) out.push(["note-spoken", spokenBefore(s.spoken, s.spoken === s.read)]);
  if (!s.allTagged) for (const t of s.tagLeft) out.push(["note-tagged", taggedPage(t.page, t.pieces)]);
  if (s.picture.length) {
    out.push(["note-picture", `${pageList(s.picture)} ${s.picture.length === 1 ? "is a picture" : "are pictures"}. I could not read ${them(s.picture.length)}. A person needs to check ${s.picture.length === 1 ? "that page" : "those pages"}.`]);
  }
  if (s.failed.length) {
    out.push(["note-failed", `I could not read ${pageList(s.failed).replace("Page", "page")}. Nothing on ${s.failed.length === 1 ? "it" : "them"} was changed. A person needs to check ${s.failed.length === 1 ? "that page" : "those pages"}.`]);
  }
  for (const n of s.notFixed) out.push(["note-not-fixed", `Page ${n.page}: I could not put ${n.pieces} ${n.pieces === 1 ? "piece" : "pieces"} of math into the PDF. The web copy still has ${them(n.pieces)}.`]);
  if (s.drawings.length) out.push(["note-drawing", drawingNote(s.drawings)]);
  return out;
}

export function renderNotes(list) {
  $("left-list").replaceChildren(...list.map(([testid, text]) => el("li", { textContent: text, dataset: { testid } })));
  $("left").hidden = list.length === 0;
}

/** Which download buttons show, and what they say (Finish.tsx). */
export function renderDownloads(m, { fixReady, writing, busy }) {
  const pdf = $("download");
  const web = $("webcopy");
  const wait = $("fix-wait");
  const webMain = m.noPdf && !m.none;
  pdf.hidden = m.none || m.noPdf;
  pdf.disabled = !fixReady || busy;
  web.hidden = m.none;
  web.textContent = webMain ? "Download the web copy" : "Web copy";
  web.className = webMain ? "pl-btn pl-btn-big" : "pl-btn-quiet pl-btn-big";
  web.disabled = busy;
  $("again").textContent = "Try another worksheet";
  $("again").className = m.none ? "pl-btn pl-btn-big" : "pl-btn-quiet";
  wait.hidden = m.none || m.noPdf || fixReady;
  wait.textContent = writing ? "Writing the fixed PDF…" : "The fixed PDF is ready soon after I finish reading.";
}

// ---------- "Can't tell" cards (Needs.tsx) ----------

export function renderNeeds(items, answers, crops, webOnlyIds, on) {
  const wrap = $("unsure-wrap");
  wrap.hidden = items.length === 0;
  if (!items.length) return $("unsure").replaceChildren();
  const left = items.filter((r) => !answers[r.id]).length;
  $("unsure-h").textContent = left ? `${left} ${left === 1 ? "piece needs" : "pieces need"} you` : "All checked by you";
  $("unsure-sub").textContent = left ? `I couldn't be sure how ${items.length === 1 ? "this one is" : "these are"} said, so I won't guess on my own.` : "Said the way you chose.";
  $("unsure").replaceChildren(...items.map((r) => needCard(r, answers[r.id], crops[r.id], webOnlyIds.includes(r.id), on)));
}

function cropBox(r, crop) {
  return el("div", { className: "pl-need-crop" },
    crop ? el("img", { src: crop.src, width: crop.width, height: crop.height, alt: `The marks on page ${r.page}, in a frame, with what is printed next to them` }) : el("span", { textContent: `Page ${r.page}` }));
}

function needCard(r, answer, crop, webOnly, on) {
  const card = el("li", { className: "pl-need", id: `need-${r.id}`, tabIndex: -1, dataset: { testid: "need", page: String(r.page), ...(answer ? { done: "" } : {}) } });
  const answerWith = (text, guess = false) => on.answer(r.id, text, guess);
  card.append(el("p", { className: "pl-need-tag", textContent: answer ? `Done, page ${r.page}` : `Can't tell, page ${r.page}` }), cropBox(r, crop));
  if (answer) {
    card.append(
      el("p", { className: "pl-need-words" }, el("span", { textContent: "It will say:" }), " ", el("strong", { textContent: answer })),
      webOnly ? el("p", { className: "pl-need-why", textContent: TAGGED_NEED }) : null,
      el("div", { className: "pl-need-actions" },
        el("button", { type: "button", className: "pl-btn-quiet", textContent: "Hear it", dataset: { testid: "hear-answer" }, onclick: () => on.hear(answer) }),
        el("button", { type: "button", className: "pl-btn-quiet", textContent: "Change", onclick: () => answerWith(null) })),
    );
    return card;
  }
  const inputId = `type-${r.id}`;
  const box = el("textarea", { id: inputId, rows: 1, placeholder: "Type the words here", autocomplete: "off", enterKeyHint: "done", dataset: { testid: "type-answer" } });
  const hear = el("button", { type: "button", className: "pl-btn-quiet" });
  const use = el("button", { type: "button", className: "pl-btn" });
  const guess = guessOf(r);
  const words = () => box.value.replace(/\s+/g, " ").trim();
  // one main button: my guess while the box is empty, your words as soon as there are any
  const sync = () => {
    const mine = !words() && !!guess;
    hear.textContent = mine ? "Hear my guess" : "Hear your words";
    hear.dataset.testid = mine ? "hear-guess" : "hear-typed";
    use.textContent = mine ? "Use my guess" : "Use your words";
    use.dataset.testid = mine ? "use-guess" : "done-typed";
    hear.disabled = use.disabled = !words() && !guess;
    box.style.height = "auto";
    box.style.height = `${box.scrollHeight}px`;
  };
  box.addEventListener("input", sync);
  box.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing) return;
    e.preventDefault();
    if (words()) answerWith(words()); // Enter in an empty box never takes my guess by accident
  });
  hear.addEventListener("click", () => on.hear(words() || guess));
  use.addEventListener("click", () => (words() ? answerWith(words()) : answerWith(guess, true)));
  sync();
  card.append(
    el("p", { className: "pl-need-words" }, el("span", { textContent: guess ? "My guess:" : "I don't have a guess for this one." }), guess ? " " : null, guess ? el("strong", { textContent: guess }) : null),
    el("p", { className: "pl-need-why", textContent: whyText(r) }),
    el("div", { className: "pl-need-type" },
      el("label", { htmlFor: inputId, textContent: guess ? "Not right? Type how it should be said" : "Type how it should be said" }),
      el("div", { className: "pl-need-row" }, box, hear, use)),
  );
  return card;
}

// ---------- page map (PageMap.tsx) ----------

export function renderMap(pages, answers, onPick) {
  const map = $("map");
  map.hidden = pages.length < 2;
  if (map.hidden) return map.replaceChildren();
  const marks = pageMarks(pages, answers);
  const row = el("div", { className: "pl-map-marks", role: "toolbar", "aria-label": "Pages in this file" });
  let at = 1;
  const focus = (n) => {
    at = n;
    for (const b of row.children) b.tabIndex = Number(b.dataset.mark) === n ? 0 : -1;
    row.querySelector(`[data-mark="${n}"]`)?.focus();
  };
  row.addEventListener("keydown", (ev) => {
    const all = [...row.children];
    const across = Math.max(1, all.filter((b) => b.offsetTop === all[0].offsetTop).length);
    const to = { ArrowLeft: at - 1, ArrowRight: at + 1, ArrowUp: at - across, ArrowDown: at + across, Home: 1, End: marks.length }[ev.key];
    if (to === undefined) return;
    ev.preventDefault();
    if (to >= 1 && to <= marks.length) focus(to);
  });
  for (const m of marks) {
    row.append(el("button", {
      type: "button", className: "pl-map-mark", tabIndex: m.page === 1 ? 0 : -1, "aria-label": markLabel(m),
      dataset: { kind: m.kind, mark: String(m.page) }, onclick: () => { at = m.page; onPick(m.page); },
    }, el("span", { textContent: String(m.page) }), m.kind === "needs" ? el("span", { "aria-hidden": "true", textContent: "?" }) : null));
  }
  const key = MAP_KEY.filter(([kind]) => marks.some((m) => m.kind === kind));
  map.replaceChildren(row, el("p", { className: "pl-map-key", "aria-hidden": "true" }, ...key.map(([kind, words]) => el("span", {}, el("i", { dataset: { kind } }), words))));
}

// ---------- page by page ----------

export function renderPages(pages, answers, crops, onJump) {
  $("pages").replaceChildren(...pages.map((p, i) => pageGroup(i + 1, p, answers, crops, onJump)));
}

function pageGroup(n, p, answers, crops, onJump) {
  const ok = p.readings.filter((r) => r.status === "ok" || answers[r.id]);
  const open = p.readings.filter((r) => r.status !== "ok" && !answers[r.id]);
  const sub = p.facts.picture ? "a picture. I could not read it." : p.readings.length === 0 ? "no math found." : `${ok.length} of ${p.readings.length} in words.`;
  const rows = [
    ...open.map((r) => el("li", { className: "pg-row", dataset: { open: "" } },
      cropImg(r, crops), el("div", { className: "pg-words" },
        el("p", { className: "pg-tag", textContent: "Can't tell yet" }),
        el("button", { type: "button", className: "pl-quiet", textContent: "Answer it above", onclick: () => onJump(r.id) })))),
    ...ok.map((r) => el("li", { className: "pg-row", dataset: { testid: "row-ok" } },
      cropImg(r, crops), el("div", { className: "pg-words" },
        el("p", { className: "pg-tag", textContent: answers[r.id] ? "You chose" : "Will be read as" }),
        el("p", { className: "pg-said", textContent: `“${answers[r.id] || r.speech}”` })))),
  ];
  const quiet = !p.facts.picture && p.readings.length === 0; // nothing to show: one small line, so the pages with math stand out
  return el("section", { className: "pg", id: `page-${n}`, "aria-labelledby": `page-${n}-h`, dataset: quiet ? { quiet: "" } : {} },
    el("h3", { id: `page-${n}-h`, tabIndex: -1 }, `Page ${n}`, el("span", { className: "pg-sub", textContent: `: ${sub}` })),
    rows.length ? el("ol", { className: "pg-rows" }, ...rows) : null);
}

function cropImg(r, crops) {
  const c = crops[r.id];
  return c ? el("img", { src: c.src, alt: "", className: "pg-crop" }) : el("span", { className: "pg-crop", "aria-hidden": "true" });
}
