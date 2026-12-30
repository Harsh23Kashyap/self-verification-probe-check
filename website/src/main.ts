import "@fontsource/instrument-serif/400.css";
import "@fontsource-variable/instrument-sans/wght.css";
import "./base.css";
import "./site.css";
import { loadData, type StudyData, type Trace } from "./data";
import { readPrefs, writePrefs } from "./prefs";
import { Playback, reducedMotion } from "./playback";
import { downloadJson } from "./export";
import { plainMath } from "./math";

const PREFS_KEY = "self-verification-probe-prefs";
const HERO_TRACE = 0;
type Filter = "mixed" | "all";
interface Prefs { filter: Filter; traceId: number }

const $ = <T extends HTMLElement>(sel: string) => document.querySelector<T>(sel)!;
const status = $("#status");
const errorBox = $("#error");
const app = $("#app");
const fmt = (v: number | null, d = 3) => (v === null ? "none" : v.toFixed(d));

function el<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Record<string, string> = {}, text?: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

function label(right: boolean): HTMLElement {
  return el("span", { class: right ? "mark-right" : "mark-wrong" }, right ? "Right" : "Wrong");
}

function bar(v: number): HTMLElement {
  const b = el("span", { class: "bar", "aria-hidden": "true" });
  const i = el("i");
  i.style.width = `${Math.round(v * 100)}%`;
  b.append(i);
  return b;
}

function renderHero(t: Trace): void {
  $("#hw-title").textContent = `Saved trace ${t.id}, MATH-500`;
  $("#hw-question").textContent = plainMath(t.question);
  $("#hw-ref").textContent = plainMath(t.reference);
  const list = $("#hw-chunks");
  list.replaceChildren();
  for (const c of t.chunks) {
    const li = el("li", { class: "hw__chunk" });
    li.append(el("span", { class: "t-small muted" }, String(c.i)), el("span", { class: "hw__answer" }, plainMath(c.answer) || "(no answer text)"),
      label(c.label), bar(c.probe), el("span", { class: "hw__score" }, c.probe.toFixed(3)));
    list.append(li);
  }
}

function renderLadder(traces: Trace[], box: { width: number; height: number }): void {
  const fig = $("#ladder");
  const mixed = traces.filter((t) => t.mixed).map((t) => ({ t, mean: t.chunks.reduce((a, c) => a + c.probe, 0) / t.chunks.length }))
    .sort((a, b) => a.mean - b.mean || a.t.id - b.t.id);
  const W = Math.max(320, Math.round(box.width - 32)), H = Math.max(220, Math.round(box.height - 32)), L = 28, R = 8, T = 12, B = 28;
  const dx = (W - L - R) / mixed.length;
  const y = (v: number) => T + (1 - v) * (H - T - B);
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("aria-hidden", "true");
  const add = (tag: string, attrs: Record<string, string | number>, text?: string) => {
    const n = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
    if (text) n.textContent = text;
    svg.append(n);
    return n;
  };
  add("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), class: "lad-axis" });
  add("text", { x: 4, y: y(1) + 4 }, "1");
  add("text", { x: 4, y: y(0) + 4 }, "0");
  add("text", { x: L, y: H - 6 }, W < 600 ? "Probe score per chunk; traces by mean score" : "Probe score (vertical) for each chunk; traces sorted by their mean score (horizontal)");
  // column lines in one path, then each run of same-label dots in one path (paint order kept): ~440 elements, not ~1,640
  const r = Math.max(1.6, Math.min(3, dx * 0.38));
  const dot = (cx: number, cy: number) => `M${(cx - r).toFixed(2)} ${cy.toFixed(2)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
  let cols = "";
  const runs: { right: boolean; d: string }[] = [];
  mixed.forEach(({ t }, k) => {
    const x = L + dx * (k + 0.5);
    cols += `M${x.toFixed(2)} ${y(1).toFixed(2)}V${y(0).toFixed(2)}`;
    for (const c of t.chunks) {
      const last = runs[runs.length - 1];
      if (last && last.right === c.label) last.d += dot(x, y(c.probe));
      else runs.push({ right: c.label, d: dot(x, y(c.probe)) });
    }
  });
  add("path", { d: cols, fill: "none", class: "lad-col" });
  for (const run of runs) add("path", { d: run.d, class: run.right ? "lad-right" : "lad-wrong" });
  fig.replaceChildren(svg);
}

function within(scores: number[], labels: boolean[]): number | null {
  let wins = 0, n = 0;
  scores.forEach((r, i) => { if (!labels[i]) return; scores.forEach((w, j) => { if (labels[j]) return; n++; wins += r > w ? 1 : r === w ? 0.5 : 0; }); });
  return n ? wins / n : null;
}

function start(): void {
  status.setAttribute("aria-busy", "true");
  app.setAttribute("aria-busy", "true");
  // the hero window already shows its inlined trace, so only a window without it says it is loading
  status.textContent = heroInline ? "" : "Loading the saved traces";
  errorBox.hidden = true;
  loadData().then(ready).catch(() => {
    status.setAttribute("aria-busy", "false");
    app.setAttribute("aria-busy", "false");
    status.textContent = "";
    errorBox.hidden = false;
    const lad = document.querySelector("[data-ladder-status]");
    if (lad) lad.textContent = "The saved traces could not be loaded. Press Retry in the window at the top of the page.";
  });
}

// hands the rest of the work to a new task so no single task holds the main thread for long
const nextTask = () => new Promise<void>((r) => setTimeout(r, 0));
const size = (sel: string) => { const b = $(sel).getBoundingClientRect(); return { width: b.width, height: b.height }; };

async function ready(data: StudyData): Promise<void> {
  await nextTask();
  const traces = data.traces;
  const byId = new Map(traces.map((t) => [t.id, t]));
  // both chart boxes are read before anything on the page changes, so the read costs no extra layout
  let ladderBox = size("#ladder");
  let stripBox = size("#strip");
  // the inlined hero trace is the same record as trace 0 in data.json, so the window is redrawn only without it
  if (!heroInline) renderHero(byId.get(HERO_TRACE) ?? traces[0]);
  renderLadder(traces, ladderBox);
  // Direction B of UI-SPEC.md, kept for the side-by-side render: the ladder in place of the saved-trace window.
  if (new URLSearchParams(location.search).get("direction") === "b") {
    document.documentElement.dataset.direction = "b";
    const win = $("#hero-window");
    win.replaceChildren($("#ladder").cloneNode(true));
  }
  await nextTask();

  const claimList = $("#claim-list");
  claimList.replaceChildren(...data.claims.map((c) => el("li", {}, `${c.id}: ${c.text}`)));
  const r = data.redaction;
  const redacted = r.email + r.phone + r.name;
  const note = `Intermediate answers are model output, extracted by a local judge and checked by pattern for email addresses, phone numbers and full personal names: ${redacted} found, ${redacted} redacted.`;
  $("#redaction-note").textContent = note;
  $("#redaction-detail").textContent = note + " The questions are MATH-500 problems from the MIT-licensed MATH test set. LaTeX in questions and answers is shown as plain text; the saved data and the trace card keep the original.";
  await nextTask();

  const prefs = readPrefs<Prefs>(PREFS_KEY, { filter: "mixed", traceId: HERO_TRACE });
  let filter: Filter = prefs.filter === "all" ? "all" : "mixed";
  let current: Trace = byId.get(Number(prefs.traceId)) ?? byId.get(HERO_TRACE) ?? traces[0];
  const select = $<HTMLSelectElement>("#trace-select");
  const prev = $<HTMLButtonElement>("#prev");
  const next = $<HTMLButtonElement>("#next");
  const exportBtn = $<HTMLButtonElement>("#export");
  const rows = $("#chunk-rows");
  const playBtn = $<HTMLButtonElement>("#play");
  const pauseBtn = $<HTMLButtonElement>("#pause");
  const stepBtn = $<HTMLButtonElement>("#step");
  const playState = $("#playstate");
  let playback: Playback | null = null;

  const visible = () => (filter === "mixed" ? traces.filter((t) => t.mixed) : traces);

  function fillSelect(): void {
    const list = visible();
    if (!list.includes(current)) current = list[0];
    select.replaceChildren(...list.map((t) => {
      const q = plainMath(t.question);
      const o = el("option", { value: String(t.id) }, `Trace ${t.id}: ${q.slice(0, 60)}${q.length > 60 ? "..." : ""}`);
      if (t === current) o.selected = true;
      return o;
    }));
    select.disabled = false;
  }

  function showRows(upTo: number): void {
    rows.replaceChildren(...current.chunks.map((c, k) => {
      const tr = el("tr", k === upTo ? { class: "is-on" } : {});
      const lab = el("td");
      if (k <= upTo) lab.append(label(c.label), document.createTextNode(c.source === "judge" ? " (judge)" : ""));
      else lab.textContent = "—";
      tr.append(el("td", { class: "num" }, String(c.i)), el("td", { class: "num" }, c.end_token.toLocaleString("en-US")),
        el("td", { class: "ans" }, k <= upTo ? plainMath(c.answer) || "(no answer text)" : "Not reached yet"), lab,
        el("td", { class: "num" }, k <= upTo ? c.probe.toFixed(3) : ""));
      return tr;
    }));
  }

  function showCompare(): void {
    const box = $("#compare");
    const labels = current.chunks.map((c) => c.label);
    const probeW = within(current.chunks.map((c) => c.probe), labels);
    const posW = within(current.chunks.map((c) => c.i), labels);
    const row = (name: string, v: number | null) => {
      const d = el("div", { class: "compare__row" });
      d.append(el("span", {}, name), el("b", {}, fmt(v)), v === null ? el("span") : bar(v));
      return d;
    };
    const right = labels.filter(Boolean).length, wrong = labels.length - right;
    const items: HTMLElement[] = [row("Probe order, within this trace", probeW), row("Chunk order, within this trace", posW),
      row("Question-only score (before any reasoning)", current.question_only)];
    items.push(el("p", { class: "compare__note" }, probeW === null
      ? `This trace has ${right} right and ${wrong} wrong chunks, so it has no right-against-wrong pair and no within-trace score.`
      : `${right * wrong} right-against-wrong pairs (${right} right, ${wrong} wrong); 0.5 is chance.`));
    box.replaceChildren(...items);
  }

  function showStrip(upTo: number): void {
    const host = $("#strip");
    const b = stripBox;
    const W = Math.max(260, Math.round(b.width - 24)), H = Math.max(140, Math.round(b.height - 24)), L = 28, R = 12, T = 10, B = 24;
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("aria-hidden", "true");
    const add = (tag: string, a: Record<string, string | number>, text?: string) => {
      const n = document.createElementNS(ns, tag);
      for (const [k, v] of Object.entries(a)) n.setAttribute(k, String(v));
      if (text) n.textContent = text;
      svg.append(n);
    };
    const n = current.chunks.length;
    const x = (k: number) => L + (n === 1 ? (W - L - R) / 2 : (k * (W - L - R)) / (n - 1));
    const y = (v: number) => T + (1 - v) * (H - T - B);
    add("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), class: "st-axis" });
    add("line", { x1: L, x2: W - R, y1: y(0.5), y2: y(0.5), class: "st-half" });
    add("text", { x: 4, y: y(1) + 4 }, "1");
    add("text", { x: 4, y: y(0.5) + 4 }, "0.5");
    add("text", { x: 4, y: y(0) + 4 }, "0");
    add("text", { x: L, y: H - 4 }, `Chunks 1 to ${n}, in order`);
    const shown = current.chunks.slice(0, upTo + 1);
    if (shown.length > 1) add("polyline", { points: shown.map((c, k) => `${x(k)},${y(c.probe)}`).join(" "), class: "st-line" });
    shown.forEach((c, k) => {
      add("circle", { cx: x(k), cy: y(c.probe), r: 5, class: c.label ? "lad-right" : "lad-wrong" });
      if (k === upTo) add("circle", { cx: x(k), cy: y(c.probe), r: 9, class: "st-on" });
    });
    host.replaceChildren(svg);
  }

  function showPreview(): void {
    const labels = current.chunks.map((c) => c.label);
    const card = { trace_id: current.id, within_probe: within(current.chunks.map((c) => c.probe), labels),
      within_position: within(current.chunks.map((c) => c.i), labels), chunks: current.chunks.slice(0, 2) };
    $("#card-preview").textContent = JSON.stringify(card, null, 1) + (current.chunks.length > 2 ? "\n(and the remaining chunks)" : "");
  }

  function makePlayback(): void {
    playback = new Playback(current.chunks.length, 900, (i) => { showRows(i); showStrip(i); }, (s) => {
      playState.textContent = s === "playing" ? "Playing" : s === "paused" ? "Paused" : "Done, all chunks shown";
    });
  }

  function show(t: Trace): void {
    current = t;
    playback?.pause();
    makePlayback();
    select.value = String(t.id);
    const list = visible();
    const k = list.indexOf(t);
    prev.disabled = k <= 0;
    next.disabled = k >= list.length - 1;
    $("#bench-question").textContent = `Trace ${t.id}. ${plainMath(t.question)} Reference answer: ${plainMath(t.reference)}`;
    showRows(t.chunks.length - 1);
    showStrip(t.chunks.length - 1);
    showCompare();
    showPreview();
    playState.textContent = "Ready";
    writePrefs(PREFS_KEY, { filter, traceId: t.id });
  }

  for (const input of document.querySelectorAll<HTMLInputElement>("input[name=filter]")) {
    input.checked = input.value === filter;
    input.addEventListener("change", () => { filter = input.value === "all" ? "all" : "mixed"; fillSelect(); show(current); });
  }
  select.addEventListener("change", () => { const t = byId.get(Number(select.value)); if (t) show(t); });
  prev.addEventListener("click", () => { const l = visible(); const k = l.indexOf(current); if (k > 0) show(l[k - 1]); });
  next.addEventListener("click", () => { const l = visible(); const k = l.indexOf(current); if (k < l.length - 1) show(l[k + 1]); });
  playBtn.addEventListener("click", () => { if (!playback) return; playback.reset(); playback.play(); });
  pauseBtn.addEventListener("click", () => playback?.pause());
  stepBtn.addEventListener("click", () => {
    if (!playback) return;
    playback.pause();
    const on = rows.querySelector("tr.is-on");
    const k = on ? [...rows.children].indexOf(on) : -1;
    // The initial view shows the complete trace. Start at the first chunk when stepping from the end.
    const next = (k + 1) % current.chunks.length;
    playback.jump(next);
    playState.textContent = `Chunk ${next + 1} of ${current.chunks.length}`;
  });
  const syncMotion = () => { playBtn.hidden = reducedMotion.matches; pauseBtn.hidden = reducedMotion.matches; };
  syncMotion();
  reducedMotion.addEventListener("change", syncMotion);

  exportBtn.addEventListener("click", () => {
    const labels = current.chunks.map((c) => c.label);
    downloadJson(`self-verification-probe-trace-${current.id}.json`, {
      kind: "trace-card",
      trace_id: current.id,
      question: current.question,
      reference: current.reference,
      question_only: current.question_only,
      chunks: current.chunks,
      within_probe: within(current.chunks.map((c) => c.probe), labels),
      within_position: within(current.chunks.map((c) => c.i), labels),
      source: data.sources.traces,
    }, data, ["C1", "C6"]);
  });
  exportBtn.disabled = false;

  fillSelect();
  await nextTask();
  show(current);
  const redraw = (): void => {
    const lb = size("#ladder"), sb = size("#strip");
    if (lb.width !== ladderBox.width || lb.height !== ladderBox.height) { ladderBox = lb; renderLadder(traces, ladderBox); }
    if (sb.width !== stripBox.width || sb.height !== stripBox.height) {
      stripBox = sb;
      const on = rows.querySelector("tr.is-on");
      showStrip(on ? [...rows.children].indexOf(on) : current.chunks.length - 1);
    }
  };
  // once the new rows and options have been drawn, check in a later task that neither chart box moved
  await new Promise<void>((r) => requestAnimationFrame(() => setTimeout(r, 0)));
  redraw();
  let resizeTimer = 0;
  window.addEventListener("resize", () => {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(redraw, 150);
  });
  status.textContent = "";
  status.setAttribute("aria-busy", "false");
  app.setAttribute("aria-busy", "false");
  app.setAttribute("data-ready", "");
}

const inlineHero = document.querySelector("#hero-trace");
let heroInline = false;
if (inlineHero?.textContent) { try { renderHero(JSON.parse(inlineHero.textContent) as Trace); heroInline = true; status.textContent = ""; } catch { /* the window fills from data.json instead */ } }
$("#retry").addEventListener("click", () => start());
// data.json (about 0.5 MB) is fetched once the first screen has drawn and entered: 1.5 s after load, or at
// the first scroll, key or pointer press, whichever comes first. The hero window already holds its trace.
let started = false;
const kick = (): void => { if (started) return; started = true; start(); };
for (const ev of ["scroll", "keydown", "pointerdown", "touchstart"]) addEventListener(ev, kick, { once: true, passive: true });
if (document.readyState === "complete") setTimeout(kick, 1500);
else addEventListener("load", () => setTimeout(kick, 1500), { once: true });
