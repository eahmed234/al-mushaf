/** The demo page: pick a rāwī and any exported page (public/page/index.json lists them), previous/next, draw it (SVG or
 *  Canvas), marks on/off, side by side with Ḥafṣ. */
import { MADINA, Shaper } from "./shape.ts";
import { fitNatural, layoutPage, sliceGeometry, widestLine, type PageView } from "./layout.ts";
import { fitMadina, madinaGeometry } from "./justify.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const rawiSel = $<HTMLSelectElement>("rawi"), pageIn = $<HTMLInputElement>("page");
const prev = $<HTMLButtonElement>("prev"), next = $<HTMLButtonElement>("next"), pageInfo = $("pageinfo");
const marks = $<HTMLInputElement>("marks"), side = $<HTMLInputElement>("side"), painter = $<HTMLSelectElement>("painter");
const fitSel = $<HTMLSelectElement>("fit");
const stats = $("stats"), main = $("pages");

const NAMES: Record<string, string> = {
  hafs: "Ḥafṣ", warsh: "Warsh", qalun: "Qālūn", susi: "al-Sūsī", duri_abuamr: "al-Dūrī ʿan Abī ʿAmr", bazzi: "al-Bazzī",
  qunbul: "Qunbul", hisham: "Hishām", ibn_dhakwan: "Ibn Dhakwān", shuba: "Shuʿbah", khalaf_an_hamzah: "Khalaf ʿan Ḥamzah",
  khallad: "Khallād", abul_harith: "Abū al-Ḥārith", duri_kisai: "al-Dūrī ʿan al-Kisāʾī", ibn_wardan: "Ibn Wardān",
  ibn_jammaz: "Ibn Jammāz", ruways: "Ruways", rawh: "Rawḥ", ishaq: "Isḥāq", idris: "Idrīs",
};

const t0 = performance.now();
const [shaper, index] = await Promise.all([
  fetch(`/${MADINA.file}`).then((r) => r.arrayBuffer()).then((b) => Shaper.load(b, MADINA)),
  fetch("/page/index.json").then((r) => r.json() as Promise<{ file: string; ruwat: Record<string, number[]> }>),
]);
const coldStart = performance.now() - t0;

const ruwat = Object.keys(index.ruwat).sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));
const q = new URLSearchParams(location.search);
rawiSel.value = q.get("rawi") && index.ruwat[q.get("rawi")!] ? q.get("rawi")! : ruwat[0];
pageIn.value = q.get("page") ?? String(index.ruwat[rawiSel.value][0]);
marks.checked = q.get("marks") !== "0";
side.checked = q.get("side") === "1";
painter.value = q.get("painter") ?? "svg";
fitSel.value = q.get("fit") === "natural" ? "natural" : "justified";

const views = new Map<string, Promise<PageView>>();
function view(rawi: string, page: number): Promise<PageView> {
  if (!index.ruwat[rawi]?.includes(page)) return Promise.reject(new Error(`no page view for ${rawi} page ${page}`));
  const file = index.file.replace("{rawi}", rawi).replace("{page3}", String(page).padStart(3, "0"));
  if (!views.has(file)) views.set(file, fetch("/" + file).then((r) => r.json()));
  return views.get(file)!;
}

/** The exported page nearest `p` for the rāwī (and for Ḥafṣ too when shown beside him). */
function pages(): number[] {
  const own = index.ruwat[rawiSel.value] ?? [];
  return side.checked && rawiSel.value !== "hafs" ? own.filter((p) => index.ruwat.hafs?.includes(p)) : own;
}
function nearest(p: number): number {
  const ps = pages();
  return ps.reduce((a, b) => (Math.abs(b - p) < Math.abs(a - p) ? b : a), ps[0]);
}
function step(d: number) {
  const ps = pages(), k = ps.indexOf(+pageIn.value);
  const j = Math.min(ps.length - 1, Math.max(0, (k < 0 ? ps.indexOf(nearest(+pageIn.value)) : k) + d));
  pageIn.value = String(ps[j]);
  draw();
}
prev.addEventListener("click", () => step(-1));
next.addEventListener("click", () => step(1));
addEventListener("keydown", (e) => {
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  // a muṣḥaf turns right to left: ← is the next page
  if (e.key === "ArrowLeft") step(1);
  if (e.key === "ArrowRight") step(-1);
});

async function draw() {
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || 1);
  pageIn.value = String(page);
  const ps = pages();
  prev.disabled = page === ps[0];
  next.disabled = page === ps[ps.length - 1];
  const span = ps.length && ps[ps.length - 1] - ps[0] + 1 === ps.length;
  pageInfo.textContent = !ps.length ? "no pages" : span && ps[0] === 1 ? `of ${ps.length}` : `${ps.length} pages, ${ps[0]}–${ps[ps.length - 1]}`;
  const u = new URL(location.href);
  u.search = new URLSearchParams({ rawi, page: String(page), marks: marks.checked ? "1" : "0", side: side.checked ? "1" : "0", painter: painter.value, fit: fitSel.value }).toString();
  history.replaceState(null, "", u);
  try {
    const ruw = side.checked && rawi !== "hafs" ? ["hafs", rawi] : [rawi];
    const vs = await Promise.all(ruw.map((r) => view(r, page)));
    const tl = performance.now();
    // justified: one font size for the whole muṣḥaf; natural: one scale for the pages shown, the widest line fits
    // 1000 px (render/slice.py)
    const natural = fitSel.value === "natural";
    const geometry = natural ? sliceGeometry(1000 / widestLine(shaper, vs), shaper.upem) : madinaGeometry(1040, shaper.upem);
    const lists = vs.map((v) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry, marks: marks.checked, fitLine: natural ? fitNatural : fitMadina }));
    const tp = performance.now();
    main.replaceChildren();
    main.classList.toggle("two", vs.length > 1);
    vs.forEach((v, i) => {
      const box = document.createElement("section");
      box.className = "page";
      box.innerHTML = `<h2>${NAMES[v.rawi] ?? v.rawi}<span class="ref">page ${v.page} · ${v.ref.replace("-", "–")}</span></h2>`;
      const dl = lists[i];
      if (painter.value === "svg") {
        box.insertAdjacentHTML("beforeend", toSVG(dl, shaper));
      } else {
        const c = document.createElement("canvas");
        const dpr = devicePixelRatio || 1;
        c.width = Math.ceil(dl.width * dpr);
        c.height = Math.ceil(dl.height * dpr);
        const ctx = c.getContext("2d")!;
        ctx.scale(dpr, dpr);
        toCanvas(ctx, dl, shaper);
        box.append(c);
      }
      main.append(box);
    });
    const te = performance.now();
    const w = lists.flatMap((l) => l.warnings);
    stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms · ` +
      `${lists.reduce((a, l) => a + l.glyphs.length, 0)} glyphs` + (w.length ? ` · ${w.length} warnings` : "");
    (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, warnings: w };
    $("error").textContent = "";
  } catch (e) {
    $("error").textContent = String(e instanceof Error ? e.stack ?? e.message : e);
  }
}
for (const el of [rawiSel, pageIn, marks, side, painter, fitSel]) el.addEventListener("change", draw);
await draw();
