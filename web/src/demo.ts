/** The demo page: pick a rāwī and page, draw it (SVG or Canvas), marks on/off, side by side with Ḥafṣ. */
import { MADINA, Shaper } from "./shape.ts";
import { layoutPage, sliceGeometry, widestLine, type PageView } from "./layout.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const rawiSel = $<HTMLSelectElement>("rawi"), pageSel = $<HTMLSelectElement>("page");
const marks = $<HTMLInputElement>("marks"), side = $<HTMLInputElement>("side"), painter = $<HTMLSelectElement>("painter");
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
  fetch("/page/index.json").then((r) => r.json() as Promise<{ rawi: string; page: number; file: string }[]>),
]);
const coldStart = performance.now() - t0;

const ruwat = [...new Set(index.map((e) => e.rawi))].sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));
for (const p of [...new Set(index.map((e) => e.page))].sort((a, b) => a - b)) pageSel.add(new Option(String(p), String(p)));
const q = new URLSearchParams(location.search);
rawiSel.value = q.get("rawi") ?? "warsh";
pageSel.value = q.get("page") ?? "19";
marks.checked = q.get("marks") !== "0";
side.checked = q.get("side") === "1";
painter.value = q.get("painter") ?? "svg";

const views = new Map<string, Promise<PageView>>();
function view(rawi: string, page: number): Promise<PageView> {
  const e = index.find((x) => x.rawi === rawi && x.page === page);
  if (!e) return Promise.reject(new Error(`no page view for ${rawi} page ${page}`));
  if (!views.has(e.file)) views.set(e.file, fetch("/" + e.file).then((r) => r.json()));
  return views.get(e.file)!;
}

async function draw() {
  const rawi = rawiSel.value, page = +pageSel.value;
  const u = new URL(location.href);
  u.search = new URLSearchParams({ rawi, page: String(page), marks: marks.checked ? "1" : "0", side: side.checked ? "1" : "0", painter: painter.value }).toString();
  history.replaceState(null, "", u);
  try {
    const ruw = side.checked && rawi !== "hafs" ? ["hafs", rawi] : [rawi];
    const vs = await Promise.all(ruw.map((r) => view(r, page)));
    const tl = performance.now();
    // one scale for the pages shown: the widest line fits 1000 px (render/slice.py)
    const ppu = 1000 / widestLine(shaper, vs);
    const lists = vs.map((v) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: sliceGeometry(ppu, shaper.upem), marks: marks.checked }));
    const tp = performance.now();
    main.replaceChildren();
    main.classList.toggle("two", vs.length > 1);
    vs.forEach((v, i) => {
      const box = document.createElement("section");
      box.className = "page";
      box.innerHTML = `<h2>${NAMES[v.rawi] ?? v.rawi} · page ${v.page} · ${v.ref}</h2>`;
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
for (const el of [rawiSel, pageSel, marks, side, painter]) el.addEventListener("change", draw);
await draw();
