"""What the review sheets share (pipeline/farsh_text_sheet.py): the ruwāt's Arabic names, a book page as an embedded
JPEG, and the page template (rows marked right / wrong with a note; "Copy answers" gives JSON to paste back).
"""
import base64
import html

import pymupdf

from mushaf_core.paths import BOOKS
from ..futuh.rows import RUWAT

RAWI_AR = dict(zip(RUWAT, ["قالون", "ورش", "البزي", "قنبل", "الدوري (أبو عمرو)", "السوسي", "هشام",
                           "ابن ذكوان", "شعبة", "حفص", "خلف (عن حمزة)", "خلاد", "أبو الحارث",
                           "الدوري (الكسائي)", "ابن وردان", "ابن جماز", "رويس", "روح", "إسحاق", "إدريس"]))

_DOCS = {}


def page_img(book, n, zoom=1.35):
    doc = _DOCS.setdefault(book, pymupdf.open(BOOKS / f"{book}.pdf"))
    pix = doc[n - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    return base64.b64encode(pix.tobytes("jpg", jpg_quality=72)).decode()


def esc(s):
    return html.escape(str(s))


TEMPLATE = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Profile review</title>
<style>
:root {{ --bg:#fbfaf7; --fg:#1d1c1a; --muted:#6b675f; --line:#e2ded5; --card:#ffffff; --accent:#2f5d50;
        --ok:#2e7d4f; --bad:#b3412e; --tag:#efe9dc; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#171614; --fg:#ece9e2; --muted:#a29d93; --line:#34312c;
        --card:#1f1d1a; --accent:#7fb8a6; --ok:#6cc391; --bad:#e07a63; --tag:#2c2924; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.6 "Noto Naskh Arabic","Amiri",serif; }}
header {{ position:sticky; top:0; z-index:2; background:var(--bg); border-bottom:1px solid var(--line);
         padding:10px 16px; display:flex; gap:12px; align-items:center; flex-wrap:wrap; }}
header h1 {{ font-size:18px; margin:0; }}
header .count {{ color:var(--muted); font:13px system-ui,sans-serif; }}
header button {{ margin-inline-start:auto; font:14px system-ui,sans-serif; padding:6px 12px; border-radius:6px;
                border:1px solid var(--accent); background:var(--accent); color:var(--bg); cursor:pointer; }}
nav {{ padding:8px 16px; display:flex; flex-wrap:wrap; gap:6px 14px; font-size:14px; border-bottom:1px solid var(--line); }}
nav a {{ color:var(--accent); text-decoration:none; }}
main {{ padding:0 16px 40px; }}
.intro {{ font:14px/1.6 system-ui,sans-serif; color:var(--muted); direction:ltr; text-align:left; max-width:900px; }}
section {{ border-bottom:1px solid var(--line); padding:18px 0; scroll-margin-top:64px; }}
h2 {{ font-size:20px; margin:0 0 10px; }}
.en {{ font:12px system-ui,sans-serif; color:var(--muted); direction:ltr; unicode-bidi:isolate; }}
.split {{ display:grid; grid-template-columns:minmax(0,1.1fr) minmax(0,1fr); gap:16px; align-items:start; }}
@media (max-width:1100px) {{ .split {{ grid-template-columns:1fr; }} .pages {{ position:static; max-height:none; }} }}
table {{ border-collapse:collapse; width:100%; background:var(--card); }}
th, td {{ border:1px solid var(--line); padding:6px 8px; vertical-align:top; text-align:right; }}
td.who {{ width:22%; }}
th {{ font:13px system-ui,sans-serif; color:var(--muted); }}
td.wj .cite {{ font:12px system-ui,sans-serif; direction:ltr; text-align:left; color:var(--accent); margin-top:2px; }}
td.wj > div {{ font:12.5px/1.5 system-ui,sans-serif; direction:ltr; text-align:left; color:var(--muted); margin-top:4px; }}
td.wj b {{ color:var(--fg); font-weight:600; }}
.tag {{ font:11px system-ui,sans-serif; background:var(--tag); border-radius:4px; padding:1px 6px; margin-inline-start:4px; }}
.tag.opt {{ color:var(--accent); }}
td.mark {{ width:120px; font:13px system-ui,sans-serif; }}
td.mark label {{ margin-inline-end:8px; cursor:pointer; }}
td.mark textarea {{ width:100%; margin-top:4px; font:12px system-ui,sans-serif; background:var(--bg); color:var(--fg);
                    border:1px solid var(--line); border-radius:4px; }}
tr.ok td {{ background:color-mix(in srgb, var(--ok) 10%, transparent); }}
tr.wrong td {{ background:color-mix(in srgb, var(--bad) 12%, transparent); }}
.pages {{ display:flex; flex-direction:column; gap:10px; max-height:85vh; overflow:auto; position:sticky; top:64px; }}
figure {{ margin:0; background:var(--card); border:1px solid var(--line); }}
figcaption {{ font:12px system-ui,sans-serif; color:var(--muted); padding:4px 8px; }}
figure img {{ width:100%; display:block; min-height:200px; }}
.rule {{ font:13px system-ui,sans-serif; direction:ltr; text-align:left; }}
ul {{ font:13px system-ui,sans-serif; direction:ltr; text-align:left; color:var(--muted); }}
</style></head><body>
<header><h1>مراجعة جدول الأصول</h1><span class="count" id="count"></span>
<button id="copy">Copy answers</button></header>
<nav><a href="#durrah_rule">منهج الدرة</a>{nav}</nav>
<main>
<p class="intro">{n_cats} sections, {n_rows} rows, each beside the
pages it cites (file page = printed page). Mark each row ✓ or ✗ and add a note where needed; marks are kept in
this browser. "Copy answers" puts them on the clipboard as JSON to paste back to Claude.
Pages from al-Īḍāḥ pp. 40–43 (the Durrah rule) are shown once, below.</p>
<p class="intro">Not in the table yet:</p><ul>{not_read}</ul>
{intro}{sections}
</main>
<script>
const IMGS = {imgs};
const KEY = "profile-review-v1";
let state = {{}};
try {{ state = JSON.parse(localStorage.getItem(KEY) || "{{}}"); }} catch (e) {{}}
function save() {{ try {{ localStorage.setItem(KEY, JSON.stringify(state)); }} catch (e) {{}} count(); }}
function count() {{
  const rows = document.querySelectorAll("tr[data-id]");
  const done = Object.values(state).filter(v => v.mark).length;
  document.getElementById("count").textContent = done + " / " + rows.length + " reviewed";
}}
document.querySelectorAll("tr[data-id]").forEach(tr => {{
  const id = tr.dataset.id, s = state[id] || {{}};
  const ta = tr.querySelector("textarea");
  if (s.mark) {{ tr.classList.add(s.mark); const r = tr.querySelector(`input[value="${{s.mark}}"]`); if (r) r.checked = true; }}
  if (s.note) ta.value = s.note;
  tr.querySelectorAll("input").forEach(inp => inp.addEventListener("change", () => {{
    state[id] = {{...(state[id] || {{}}), mark: inp.value}};
    tr.classList.remove("ok", "wrong"); tr.classList.add(inp.value); save();
  }}));
  ta.addEventListener("input", () => {{ state[id] = {{...(state[id] || {{}}), note: ta.value}}; save(); }});
}});
const io = new IntersectionObserver(es => es.forEach(e => {{
  if (e.isIntersecting) {{ const img = e.target; img.src = "data:image/jpeg;base64," + IMGS[img.dataset.src]; io.unobserve(img); }}
}}), {{rootMargin: "600px"}});
document.querySelectorAll("img[data-src]").forEach(i => io.observe(i));
document.getElementById("copy").addEventListener("click", async () => {{
  const out = JSON.stringify(state, null, 1);
  try {{ await navigator.clipboard.writeText(out); document.getElementById("copy").textContent = "Copied"; }}
  catch (e) {{ prompt("Copy:", out); }}
}});
count();
</script></body></html>
"""
