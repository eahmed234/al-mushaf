# STATUS

The handoff for the next session: where things are, what is open, what comes next. Kept short on purpose; replace
lines, don't append. Overview: [README.md](README.md). Rules: [docs/decisions.md](docs/decisions.md). The log:
[docs/history-2026-12.md](docs/history-2026-12.md) (older: [docs/history.md](docs/history.md)). Batch procedure:
[docs/extraction.md](docs/extraction.md). Rendering: [docs/render.md](docs/render.md).

## State

Numbers are as recorded in the log; none was re-run for this file.

**Lower half (data + engine)**

| What | State | As recorded on | Command |
|---|---|---|---|
| Farsh built | sūrahs 1-17 (`data/farsh_books/001-017.yaml`, `data/farsh_text`); 16-17 audited, **uncommitted** | 2026-12-04 (batch 5) | `ls data/farsh_books` |
| Uṣūl | frozen for all 114 sūrahs; uṣūl debt closed; thaw of 2026-12-04 (sakt on the openings, Yaʿqūb's hāʾ, yāʾ of tanbīh) committed ab4aae2 | 2026-12-04 | `python3 -m pipeline.usul_freeze` |
| KFGQPC, 1-17 | 300,062 / 300,340 words agree, open 2 (17:60:10, `imala_ruya_wasl_sakin`); 1-15 unchanged 272,894 / 273,140, open 0 | 2026-12-04 (batch 5, re-run by the auditor) | `python3 -m checks.api --surah $(seq 1 17)` |
| Uṣūl debt | open 0, unread 0 | 2026-12-03 | `python3 -m checks.usul_debt` |
| Listed entries | 371 open pairs in 43 entries, all documented (`usul_listed_open_after_thaw`) | 2026-12-04 | `python3 -m checks.usul_listed` |
| Verse counts | 0 problems | 2026-12-02 | `python3 -m checks.counts` |
| Tests | 461 OK (45 modules); web `npm test` 67, typecheck clean | 2026-12-04 | `python3 tools/test.py` |
| Uṣūl problems | 5 open in `data/usul_problems.yaml` (below) | 2026-12-04 | `python3 -m pipeline.usul_problems` |

**Upper half (render + web)**

- Line breaks for all 604 Madinah pages (`data/layout/madinah15.json`). Page view schema 5 (pause signs, ḥizb /
  sajdah signs per rāwī, āyah ends and numbers per rāwī's count, rukūʿ marks; a farsh word marked only where its
  reading differs from Ḥafṣ's, its differing letters in `diff`); 2,717 views exported (Ḥafṣ, Warsh, al-Sūsī pages
  1-604; all twenty pages 1-49), 2026-12-04.
- Colouring: a coloured letter's entry stroke (the previous glyph's connector) takes its colour (`layout.ts exitEnd`,
  `DrawGlyph.join`); farsh letters coloured, no bar where a letter differs. Committed 5672006.
- **Pause signs in the gap** (Eisa, 2026-12-04): drawn between the words at the alif's height, the gap given a floor
  the fit keeps; at a line's end over the word's end; DigitalKhatt's fit keeps them in the word. Signs within 40
  units of another glyph, all exported views: 3,335 → 0 (`node web/scripts/pause_collisions.ts`); sheets
  `build/print_sheets/pause/`. View unchanged (schema 5). Committed 5fba9de. [docs/render.md §3](docs/render.md).
- **Bars and key** (Eisa, 2026-12-04, "the underlines and keys overlap horribly"): no text under a word (colour only;
  names in the legend, word card, tooltip), bars inset so neighbours stand apart, the legend measured and wrapped
  (HTML under the page in the demo). Overlaps over all packs, twenty ruwāt, default / worst-case choice: 3,384 / 5,290
  → 0 / 0 (`node web/scripts/mark_overlaps.ts`); sheets `build/print_sheets/bars/`. Committed (948c203) and deployed 2026-12-04.
- **Print sheets** (`tools/print_sheet.py`, `tools/print_books.json`): Eisa's twelve printed muṣḥafs (`books/*-ED-6.pdf`)
  beside the render; muṣḥaf page n is PDF page n + 4 in all twelve (checked at 1, 302, 604). [docs/checks.md §6](docs/checks.md).
- Reading packs for all twenty ruwāt over **pages 1-267 (sūrahs 1-15)** (16-17 not packed yet); `render.pack prove`: 16,908 random choices
  equal the engine, 1,732 refused, 0 failures (rebuilt 2026-12-04 after the thaw); `npm test` 67.
- `web/`: options panel per rāwī and page, whole-muṣḥaf choice checked against all constraints, refusals with fix
  buttons, mobile bottom sheet, word card, rukūʿ toggle, justification with the 16,500-unit text block. Layers 4
  and 5, the rukūʿ marks and the justification changes and everything committed up to 5fba9de were **deployed 2026-12-04** (al-mushaf.pages.dev,
  `npm run deploy`).

## In flight / open

Committed 5672006 (2026-12-04, audited): the print sheets tool, page view and pack schema 5 (farsh marks), letter joins; the farsh written text: Abū Jaʿfar's عشر 9:36:7, 12:4:9 (sukūn on the ʿayn) and اثنا 9:36:6 (idah 270), the rasm kept (Eisa's ruling) at 34 slots (class b), `checks.farsh_written` (named letter, rasm); sheet `build/farsh_written/print_vs_text.png`. Open problems known and documented, not yet fixed:

- **Thaw of 2026-12-04** (Eisa's approval), committed ab4aae2, audited: Abū Jaʿfar's sakt on all thirty openings, every letter
  (idah 188), and the sīn drawn over its own letter with clear air, joins lengthened rather than signs stacked (`web/src/layout.ts` `SAKT`; Eisa's "too cluttered"; `build/print_sheets/sakt_openings.png`); Yaʿqūb's hāʾ (idah 54-60: bare mīm, the dual
  before a waṣl, Ruways' fifteen dropped-yāʾ places), the same bare-mīm cause fixed for Ḥamzah's three words (wafi 51; its own entry and `build/thaw_1204/hamzah.md`), and his dual عليهما back to kasr (`ha_jam_hamzah_dual`, fixed); the
  yāʾ / hāʾ of tanbīh munfaṣil only. Before / after of every rāwī over 114 sūrahs: `build/thaw_1204/diff.md` (other 0).
  Log: "Thaw of 2026-12-04".
- `data/usul_problems.yaml` open: `jaa_al_ishba_spelling` (wafi 94, waits on Eisa below), `idgham_kabir_list_misses`
  (12 places; needs al-Budūr's nine list pages read from the PDF images), `usul_listed_open_after_thaw` (371 pairs),
  `imala_ruya_wasl_sakin` (الرؤيا 17:60:10 marked in waṣl before a sākin against wafi 155; seven ruwāt; whether other
  listed imālah words leak the same way is not checked),
  `ya_idafa_fussilat_rabbi_on_ila` («إلى ربي إن» stored at 41:50:18, not 41:50:19; fix when sūrah 41 is built).
- Found by the auditor, not fixed (lower half, needs a thaw): وَزَادَهُۥ 2:247:31 gets no `imala_zad` (the ṣilah's
  small wāw is its own cluster; wafi 150-151); `khallad_sakt_al_waqf` in `data/constraints.yaml` names `waqf_al`,
  no longer a key, so it is enforced nowhere. See the log, "Upper half", API thaw and Layer 1 (2026-12-03).
- Found while writing the docs (2026-12-04), not fixed: `data/profiles.yaml` rows with commas in a flow-style `cite`
  lose every page after the first on load (frozen file); `pipeline/usul_freeze.py` and the guard name
  `data/farsh_usul_explained.yaml`, which does not exist; `render/slice.py` and `render/layout.py` are off the live
  path but make the reference files two cross-checks read (`build/render_slice/`), so they stay; stale "schema 3" comments in `web/src/pack.ts` and `layout.ts`; the published font has
  no licence file beside it in `web/public/`.
- Rendering loose ends (log, Upper half 2026-12-03): `render/page.py` still adds the stale `mark_on_waqf_form` note;
  on pages 34, 85, 258, 317, 354, 355 a rāwī's verse runs over the page and the last word is read as a stop;
  `render/slice.py` and the place-key header show Ḥafṣ's verse; `farsh_feature` has no catalogue label.

## Waits on Eisa

Readings (details and pages in the log entry named):

1. **Warsh's آلآن** 10:51, 10:91: [qaṣr, tawassuṭ, ṭūl] with qaṣr first (as now), or qaṣr only (the «بعض» view);
   wafi 76-77. Log: "The documented uṣūl problems fixed (2026-12-02)".
2. **جاء آل's ishbāʿ wajh** 15:61, 54:41: spelt with a maddah until a page or print decides; wafi 94. Same entry.
3. **Farsh where al-Futūḥ and the books differ** (data follows the books): 7:169 تعقلون Yaʿqūb (idah 245 vs v2 p285
   fn 1); 5:69 الصابئون (wafi 204, budur 95 vs v2 p20 fn 1); 6:161 قيما Yaʿqūb (v2 p171); 3:37:13 زكرياء Yaʿqūb
   (v1 p298 fn 2). Log: "Waits on Eisa".
4. **Judgement calls to look at:** 7:49 لا خوف Yaʿqūb (idah 194); 8:9 مردفين Qunbul (wafi 278); 9:117 العسرة Abū
   Jaʿfar (idah 46); idah 266 fn 3 (يحسبن 8:59, not extracted); 7:142 وواعدنا (box v2 pp261-262). Log: "Waits on Eisa".
   From batch 5: Ibn Dhakwān's default at ولنجزين 16:96:8 (stored nūn first; wafi 306 names the yāʾ first and both are
   read); Ḥafṣ's four sakt places (wafi 310; pending farsh rows, not in the uṣūl tables): farsh or uṣūl, before sūrah 18.
5. **Older items from 1-6** (docs/history.md, 2026-11-28 entries): يطهرن 2:222, ترجع 2:210, خطوات 2:208, 3:195
   قاتلوا / قتلوا, نغفر 2:58; ٱطۡمَأۡنَنتُمۡ 4:103; Yaʿqūb at 2:48 يقبل; the spelling of Nāfiʿ's hamz where the book says
   only "بالهمز"; idah 232 fn 3 (4:34); Yaʿqūb's حصرةً 4:90; the flagged listed entries (`python3 -m pipeline.anchor
   --flags`).

Counts and numbering:

6. **The twelve ruwāt KFGQPC does not print:** their numbering (now `kufi`) and their ḥizb / sajdah places (now
   Ḥafṣ's, `own: false`). Log: "Upper half", āyah ends and Layer 4.
7. **`data/counts.yaml`'s khulf defaults** (3:92, 3:97, 37:167, 67:9, 80:24, 81:26, faraid 33 fn 1; 22:78, 73:15,
   78:40, 91:14; 38:84): the table takes al-Bayān's total's side; the page numbering already follows the print.
   Log: "Waits on Eisa", verse counts.

Rendering (by eye; sheets in `build/`):

8. **78 pages** where DigitalKhatt's lines differ from KFGQPC's: DigitalKhatt kept for now; which the app follows.
9. **Justification:** the space floor; the `skipOverflow` sheets (`build/justify_skip/`); whether to try
   DigitalKhatt's own HarfBuzz build (the font's shrink features); fetching the print's page images to measure.
10. **Sūrah header** design (`build/layer4/`) and the **rukūʿ margin** placement and sizes (`build/ruku_draw/sheet/`).
11. **The basmalah between sūrahs per rāwī** needs an engine thaw (Eisa's call): the API has no basmalah choice.
12. Unclear rulings listed at the end of [docs/decisions.md](docs/decisions.md).
13. **The rasm's open slots** (`pipeline/farsh_rasm.py` `OPEN`, 26): Qunbul's and Ruways' سراط (20 slots; KFGQPC writes
   صِۜرَٰطَ), Ibn Dhakwān's عاقدتم 5:89, Ibn Wardān's سقاة / عمرة 9:19, Qunbul's ولأدراكم 10:16, Abū ʿAmr's خطاياكم
   7:161, حيي 8:42. Each with its print page there.

## Next steps

1. **Farsh batches** for sūrah 18 onwards (al-Wāfī pp. 310-383, al-Īḍāḥ pp. 299-395; idah 298 is blank), one session per batch, under
   the freeze: [docs/extraction.md](docs/extraction.md).
2. **Engine gaps** the uṣūl tables have no detector for (idghām ṣaghīr across words, tarqīq, taghlīẓ, hāʾ al-taʾnīth,
   waqf on the rasm, nūn sākinah, hāʾ al-sakt); `build/engine_gaps.md`. Each needs a thaw.
3. **Leftovers from 1-6:** the two `wanted` groups (4:81:7, 5:32:2); KFGQPC's ikhtilās marks read as the feature;
   النبيء at six places of 1-6 and the maddah in the writers' النبيء texts; `combine`'s `unplaced_*` lines for 1-6. Log: "Next steps, in order", items 0-1.
4. **Rendering:** go through the render against the printed muṣḥafs with `tools/print_sheet.py` (one sheet a page);
   the disagreements found on the first four sheets are in the log (2026-12-04, print sheets): margin notes, waqf
   signs, the hāʾ al-sakt at a stop, the prints' Kūfī numbering; deploy and collect feedback; packs for each new batch
   of sūrahs; the lower-half fixes above (with a thaw); marks design (docs/04 §2); mobile shells. [docs/render.md](docs/render.md).
5. `../mushaf`: footnotes emitted as text records; 63 footnote references unmatched.

## How to update this file

- Replace lines; don't append. Keep it under ~120 lines.
- A finished milestone: append a dated entry to the current month's history file (`docs/history-2026-12.md` this
  month) and change its line here.
- A decision goes to [docs/decisions.md](docs/decisions.md); an open question here, under Waits on Eisa.
