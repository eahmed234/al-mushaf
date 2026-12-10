"""Uṣūl guards for every farsh batch (Eisa, 2026-12-02: the uṣūl must stay consistent while furūsh are added).

    python3 -m pipeline.usul_guard frozen --surah 1-9 [--base HEAD]     # guard 1: every word of the frozen sūrahs, base vs now
    python3 -m pipeline.usul_guard usul [--base HEAD]                   # guard 2: changed entries of data/usul
    python3 -m pipeline.usul_guard farsh --surah 1-9                     # guard 3: farsh texts against the engine's uṣūl

`pipeline.batch` runs all three and puts them in its report (guard 4, the small wāw / yāʾ, is in `checks.api`).

1. **Frozen sūrahs.** The base (a git revision, default HEAD: the audited state) is unpacked with `git archive` into
   build/usul_guard/base/ and every rāwī's whole text of the frozen sūrahs read there and in the working tree through
   the engine render.engine picks (the model by default since stage 4; MUSHAF_ENGINE=old for the old one, the same
   engine in both trees): per slot the default text, every other text a single switch of his wujūh gives (checks.api's
   `candidates`), and the rules (category, chosen wajh, wujūh). A hash per rāwī per sūrah; where one differs the words are
   listed (rāwī, slot, old, new) and each change is put to the file that caused it: the working tree is copied with one
   changed file put back as the base has it, and the words that return are that file's.
2. **data/usul.** Every table entry (its `wujuh`, each case by name and rāwī, each listed entry) of the base against the
   working tree: added, removed, changed, with its cite.
3. **Farsh against uṣūl.** For every written farsh group (data/farsh_text) of the sūrahs and every rāwī it names, the
   engine's reading of the word with the farsh text (UF) against its reading of the Ḥafṣ word (UH), both with his uṣūl:
   (a) `restates`: the group's text differs from Ḥafṣ's but UF = UH (the uṣūl already give it: the row is uṣūl);
   (b) `contradicts`: a rule that changes a letter of Ḥafṣ's word that the farsh text leaves as it is does not reach that
       letter in the farsh text (the ṣilah, imālah, hamz change … is lost), and `contradicts_feature`: a rule with no
       letter (a madd, a rāʾ) that the farsh word loses although the farsh left its letters alone;
   (c) `double`: the farsh text already is what the uṣūl make of Ḥafṣ's word (F = UH) and the engine changes it again,
       or a rule changes a letter the farsh text had already changed and the same rule acts on Ḥafṣ's word.
   Items read on their page and found right go in data/farsh_usul_explained.yaml (started by batch 18-114; explained_farsh
   reads a list of groups: id, slots, ruwat, kind, cite, and a note saying why).
   Guard 3 stays on the old engine (stage 4, 2026-12-10): its `NoFarsh` overrides the old engine's own `_base_texts`,
   which the model's facade does not have (STATUS.md, stage 5).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "build" / "usul_guard"
# what a reading depends on (checks: `candidates`; tools: book.py; render: the engine factory, render.engine)
TREES = ("data", "mushaf_data", "mushaf_model", "render", "checks", "tools")
WATCHED = ("data", "mushaf_data", "mushaf_model")          # where a cause is looked for


def _range(s) -> list[int]:
    if isinstance(s, list):
        out = []
        for x in s:
            out += _range(x)
        return out
    a, _, b = str(s).partition("-")
    return list(range(int(a), int(b or a) + 1))


# --- guard 1: the frozen sūrahs -------------------------------------------------------------------

def base_tree(rev: str = "HEAD") -> tuple[Path, str]:
    """The base revision's TREES (data/, both engines, render/, checks/, tools/) unpacked (cached by their tree ids),
    sources/ linked. A base before the model (2026-12-07) has no mushaf_model/: read it with MUSHAF_ENGINE=old."""
    ids = [subprocess.run(["git", "rev-parse", f"{rev}:{t}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
           for t in TREES]
    tid = hashlib.sha1("".join(ids).encode()).hexdigest()[:12]
    d = GUARD / "base" / tid
    if not (d / "mushaf_data").exists():
        tmp = d.with_name(tid + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        arch = subprocess.run(["git", "archive", rev, *TREES], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tmp)], input=arch, check=True)
        for ln in ("sources", "books"):
            (tmp / ln).symlink_to(ROOT / ln)
        shutil.rmtree(d, ignore_errors=True)
        tmp.rename(d)
    return d, tid


_M = None


def _init(root: str) -> None:
    """The engine of the tree at `root`: render.engine's (MUSHAF_ENGINE, inherited from the guard's process, so the base
    and the working tree read the same engine; the model by default since stage 4). The snapshot uses public calls only
    (checks.api's `candidates`, `read`, the rules' cat, chosen and wujūh)."""
    global _M
    sys.path.insert(0, root)
    from render import engine
    _M = engine.Mushaf()


def _snap_job(pair: tuple[str, int]) -> tuple[str, int, dict]:
    from checks.api import _occs_once, candidates
    rawi, sura = pair
    ref = str(sura)
    with _occs_once(_M):
        cand = candidates(_M, rawi, ref)
        base = _M.read(rawi, ref, stop=False)
    out = {}
    for w in base:
        alts = sorted(t for t in cand.get(w.slot, ()) if t != w.text)
        rules = ";".join(f"{r.cat}={r.chosen}[{','.join(r.wujuh)}]" for r in sorted(w.rules, key=lambda r: r.cat))
        out[w.slot] = [w.text, alts, rules]
    return rawi, sura, out


def _snap_main(root: str, pairs: list[str], out: str, jobs: int) -> None:
    todo = [(p.split(":")[0], int(p.split(":")[1])) for p in pairs]
    res: dict = {}
    if jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(jobs, len(todo)), initializer=_init, initargs=(root,)) as ex:
            got = list(ex.map(_snap_job, todo))
    else:
        _init(root)
        got = [_snap_job(p) for p in todo]
    for rawi, sura, words in got:
        res.setdefault(rawi, {})[str(sura)] = words
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False)


def snapshot(root: Path, pairs: list[tuple[str, int]], out: Path, jobs: int | None = None) -> dict:
    """{rāwī: {sūrah: {slot: [text, [other texts], rules]}}} of the tree at `root`, read in a fresh process with that
    tree first on sys.path (so the base's own engine reads the base's own data). Each (rāwī, sūrah) comes from the result
    cache when the tree's every input file is as it was (mushaf_data.cache, keyed on `root`'s files; `--no-cache`)."""
    from mushaf_data import cache
    out.parent.mkdir(parents=True, exist_ok=True)
    res: dict = {}
    # (the tree's inputs, and this file, whose `_snap_job` reads them: the base tree has none of pipeline/)
    from render import engine   # (the engine's name: one engine's snapshot is never served for the other's)
    engine.use(engine.name())   # (set for the tree's process: a base whose factory has another default reads this one)
    key = hashlib.sha256((cache.inputs_key(Path(root).resolve()) + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
                          + engine.name()).encode()).hexdigest()[:20] if cache.enabled() else None
    where = lambda r, s: cache.CACHE / key / "guard_snap" / f"{r}_{s}.json"  # noqa: E731
    todo = [(r, s) for r, s in pairs if not (key and where(r, s).exists())]
    if todo:
        subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "_snap", "--root", str(root), "--out", str(out),
                        "--jobs", str(jobs or os.cpu_count() or 1), "--pairs", *[f"{r}:{s}" for r, s in todo]],
                       cwd=str(root), check=True)
        with gzip.open(out, "rt", encoding="utf-8") as f:
            got = json.load(f)
        for r, s in todo:
            words = got[r][str(s)]
            if key:
                p = where(r, s)
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
                tmp.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, p)
    for r, s in pairs:
        if (r, s) in todo:
            res.setdefault(r, {})[str(s)] = got[r][str(s)]
        else:
            res.setdefault(r, {})[str(s)] = json.loads(where(r, s).read_text(encoding="utf-8"))
    with gzip.open(out, "wt", encoding="utf-8") as f:  # (every pair, as before: a base snapshot is read back from it)
        json.dump(res, f, ensure_ascii=False)
    return res


def hashes(snap: dict) -> dict[str, dict[str, str]]:
    return {r: {s: hashlib.sha1(json.dumps(ws, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
                for s, ws in v.items()} for r, v in snap.items()}


def diff_words(old: dict, new: dict) -> list[dict]:
    """Every (rāwī, slot) whose text, other texts or rules differ."""
    out = []
    for r in sorted(set(old) | set(new)):
        for s in sorted(set(old.get(r, {})) | set(new.get(r, {})), key=int):
            a, b = old.get(r, {}).get(s, {}), new.get(r, {}).get(s, {})
            for slot in sorted(set(a) | set(b), key=_slot_key):
                x, y = a.get(slot), b.get(slot)
                if x != y:
                    what = "text" if (x or [None])[0] != (y or [None])[0] else "other texts" if (x or [0, 0])[1] != (y or [0, 0])[1] \
                        else "rules"
                    out.append({"rawi": r, "surah": int(s), "slot": slot, "what": what, "old": x, "new": y})
    return out


def _slot_key(s: str):
    p = s.split(":")
    return tuple(int("".join(c for c in x if c.isdigit()) or 0) for x in p) + (s,)


def _files(root: Path) -> dict[str, bytes]:
    out = {}
    for t in WATCHED:
        for p in (root / t).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc"):
                out[str(p.relative_to(root))] = p.read_bytes()
    return out


def changed_files(base: Path) -> list[str]:
    a, b = _files(base), _files(ROOT)
    return sorted(f for f in set(a) | set(b) if a.get(f) != b.get(f))


def attribute(changes: list[dict], base: Path, files: list[str], base_snap: dict) -> None:
    """Put each changed word to the file that caused it: the working tree with one file put back as the base has it, the
    affected (rāwī, sūrah) read again; a word that returns to its base form is that file's. Sets `cause` on each change."""
    pairs = sorted({(c["rawi"], c["surah"]) for c in changes})
    for c in changes:
        c["cause"] = []
    for f in files:
        tree = GUARD / "attr"
        shutil.rmtree(tree, ignore_errors=True)
        tree.mkdir(parents=True)
        for t in TREES:
            shutil.copytree(ROOT / t, tree / t, ignore=shutil.ignore_patterns("__pycache__"))
        for ln in ("sources", "books"):
            (tree / ln).symlink_to(ROOT / ln)
        if (base / f).exists():
            shutil.copyfile(base / f, tree / f)
        else:
            (tree / f).unlink()
        try:
            snap = snapshot(tree, pairs, GUARD / "attr.json.gz")
        except subprocess.CalledProcessError:  # a new file the tree cannot run without (data/counts.yaml): not attributable alone
            for c in changes:
                c.setdefault("unrun", []).append(f)
            continue
        for c in changes:
            now = snap.get(c["rawi"], {}).get(str(c["surah"]), {}).get(c["slot"])
            if now == c["old"]:
                c["cause"].append(f)
    shutil.rmtree(GUARD / "attr", ignore_errors=True)
    for c in changes:
        c["cause"] = c["cause"] or ["(no single file: a combination)"]


def frozen(suras: list[int], rev: str = "HEAD", attribute_causes: bool | None = None) -> dict:
    """Guard 1 over the frozen sūrahs: hashes per rāwī per sūrah, base and now, and every changed word with its cause.

    `attribute_causes` None (the default): put each changed word to its file only when a file of the uṣūl freeze
    (`pipeline.usul_freeze.FROZEN`) differs from the base; otherwise the farsh is the only possible cause and the per-file
    re-reads (one pass over the frozen sūrahs per changed file: 613 s in batch 2) are skipped."""
    if attribute_causes is None:
        from .usul_freeze import changed as frozen_changed
        attribute_causes = bool(frozen_changed(rev))
    from mushaf_data.ruwat import RUWAT
    base, tid = base_tree(rev)
    pairs = [(r, s) for s in suras for r in RUWAT]
    label = f"{suras[0]}-{suras[-1]}" if suras == list(range(suras[0], suras[-1] + 1)) else "_".join(map(str, suras))
    bf = GUARD / f"snap_{tid}_{label}.json.gz"
    if bf.exists():
        with gzip.open(bf, "rt", encoding="utf-8") as f:
            old = json.load(f)
    else:
        old = snapshot(base, pairs, bf)
    new = snapshot(ROOT, pairs, GUARD / f"snap_now_{label}.json.gz")
    ho, hn = hashes(old), hashes(new)
    changes = diff_words(old, new)
    files = changed_files(base)
    if changes and attribute_causes:
        attribute(changes, base, files, old)
    elif changes:
        for c in changes:
            c["cause"] = ["(not attributed: no frozen file changed, so the farsh: " + ", ".join(
                f for f in files if f.startswith(("data/farsh", "mushaf_data/farsh"))) + ")"]
    return {"base": rev, "base_tree": tid, "surahs": suras, "pairs": len(pairs),
            "hashes_differ": sorted(f"{r}:{s}" for r in hn for s in hn[r] if ho.get(r, {}).get(s) != hn[r][s]),
            "changed_files": files, "words": changes, "attributed": bool(changes and attribute_causes),
            "counts": {k: sum(1 for c in changes if c["what"] == k) for k in ("text", "other texts", "rules")}}


# --- guard 2: data/usul ---------------------------------------------------------------------------

def _entries(t: dict) -> dict[str, dict]:
    """A table's entries: `wujuh:<id>`, `case:<name>:<rāwī>`, `listed:<case>:<words>:<rāwī>`, keyed for the diff."""
    out = {}
    for w in t.get("wujuh") or []:
        out[f"wujuh:{w.get('id')}"] = w
    for c in t.get("cases") or []:
        for r, v in (c.get("ruwat") or {}).items():
            out[f"case:{c.get('case')}:{r}"] = v
    for e in t.get("listed") or []:
        k = f"listed:{e.get('case', '')}:{'،'.join(map(str, e.get('words') or []))}"
        for r, v in (e.get("ruwat") or {}).items():
            out[f"{k}:{r}"] = {"wujuh": v, "cite": e.get("cite")}  # (its places: the entry's own line)
        rest = {x: y for x, y in e.items() if x not in ("ruwat",)}
        out[f"{k}:(entry)"] = rest
    for k, v in t.items():
        if k not in ("wujuh", "cases", "listed", "notes", "filled_notes", "status", "questions", "gaps", "disagreements"):
            if not isinstance(v, (list, dict)) or k in ("what", "category"):
                out[f"meta:{k}"] = v
            else:
                out[f"{k}"] = v
    return out


def _cite(v) -> list:
    if isinstance(v, dict):
        return v.get("cite") or []
    return []


def usul_diff(rev: str = "HEAD") -> list[dict]:
    """Guard 2: every changed entry of data/usul between the base and the working tree."""
    import yaml
    base, _ = base_tree(rev)
    out = []
    names = sorted({p.name for p in (base / "data" / "usul").glob("*.yaml")} | {p.name for p in (ROOT / "data" / "usul").glob("*.yaml")})
    for n in names:
        a = yaml.safe_load((base / "data" / "usul" / n).read_text(encoding="utf-8")) if (base / "data" / "usul" / n).exists() else {}
        b = yaml.safe_load((ROOT / "data" / "usul" / n).read_text(encoding="utf-8")) if (ROOT / "data" / "usul" / n).exists() else {}
        ea, eb = _entries(a or {}), _entries(b or {})
        for k in sorted(set(ea) | set(eb)):
            if ea.get(k) != eb.get(k):
                out.append({"category": n[:-5], "entry": k, "change": "added" if k not in ea else "removed" if k not in eb else "changed",
                            "old": ea.get(k), "new": eb.get(k), "cite": _cite(eb.get(k)) or _cite(ea.get(k))})
    return out


# --- guard 3: farsh against uṣūl ------------------------------------------------------------------

def _no_farsh_class():
    """The old engine with the farsh of some slots left out. Pinned to the old engine (stage 4): it overrides the old
    engine's own `_base_texts`; the model's facade reads no farsh-free word through a public call (stage 5)."""
    from mushaf_data.api import Mushaf

    class NoFarsh(Mushaf):
        """The engine with the farsh of the slots in `skip` left out (Ḥafṣ's word there, the rāwī's uṣūl on it)."""
        skip: set = set()

        def _base_texts(self, rawi, sl, choice):
            out = super()._base_texts(rawi, sl, choice)
            for s in self.skip:
                out.pop(s, None)
            return out
    return NoFarsh


def _letters(cl: list[str]) -> list[str]:
    return [c[0] for c in cl]


def _same_letters(a: list[str], b: list[str]) -> dict[int, int]:
    """Clusters of a that stand unchanged (letter and marks) in b → their index in b."""
    m = {}
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(a2 - a1):
                m[a1 + k] = b1 + k
    return m


def _to_base(read: list[str], before: list[str], i: int) -> int | None:
    """Cluster i of the word as read → its cluster in the word before the uṣūl (aligned on the base letters)."""
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, _letters(read), _letters(before), autojunk=False).get_opcodes():
        if a1 <= i < a2:
            return b1 + (i - a1) if tag in ("equal", "replace") and b1 + (i - a1) < b2 else None
    return None


def _at(rule, slot: str) -> list[int]:
    return [i for a in rule.at if a.get("slot") == slot for i in a.get("clusters", [])]


# marks only the uṣūl write, with the words a reading uses when the page states one at the place (then the farsh row is the
# page's statement, not an uṣūl reading baked in): a ṣilah (its wāw or yāʾ, one mark: the hāʾ's vowel may change with the
# farsh, غيرِهِۦ), the imālah dot, the tas-hīl sign
USUL_MARKS = {"\u06e5\u06e6": ("a ṣilah's small wāw / yāʾ", "صلة|إشباع|اشباع|بالصلة|توصل|تتولد ياء|تتولد واو"),
              "\u065c\u06ea": ("the imālah dot (or Ḥafṣ's imālah sign)", "إمال|امال|تقليل|بين اللفظين|الإضجاع"),
              "\u06ec": ("the tas-hīl sign", "تسهيل|سهل|بين بين")}


def _count(t: str, marks: str) -> int:
    return sum(t.count(m) for m in marks)


INFO = ("masked", "feature_changed")


def classify(hafs: str, ftext: str, uh, uf, stated: str = "") -> list[dict]:
    """The guard-3 findings for one (slot, group, rāwī): `uh`, `uf` the engine's Word for the slot without and with the farsh
    text (read with marks)."""
    from mushaf_data.text import clusters
    H, F = clusters(hafs), clusters(ftext)
    UH, UF = clusters(uh.text or ""), clusters(uf.text or "")
    out = []
    catsH = {r.cat for r in uh.rules if r.cat != "farsh_feature"}
    catsF = {r.cat for r in uf.rules if r.cat != "farsh_feature"}
    keepHF = _same_letters(H, F)   # Ḥafṣ's letters the farsh leaves alone → their index in F
    changedF = set(range(len(F))) - set(keepHF.values())
    if ftext != hafs and uf.text == uh.text and not any(r.cat == "farsh_feature" for r in uf.rules):
        out.append({"kind": "restates", "detail": "the uṣūl already give this text"})
    if ftext == uh.text and uh.text != hafs and uf.text != uh.text:
        out.append({"kind": "double", "detail": f"the farsh text is already the uṣūl's reading; read again it becomes {uf.text}"})
    else:
        # the farsh text already holds what a rule makes of Ḥafṣ's letter, and the same rule acts on it again
        for r in uf.rules:
            if r.cat not in catsH or not r.text_visible:
                continue
            made = {UH[k] for rh in uh.rules if rh.cat == r.cat for k in _at(rh, uh.slot) if k < len(UH)}
            for i in _at(r, uf.slot):
                j = _to_base(UF, F, i)
                if j is not None and j in changedF and F[j] in made:
                    out.append({"kind": "double", "detail": f"letter {j} of the farsh text ({F[j]}) is already what {r.cat} "
                                                           f"makes of Ḥafṣ's word, and {r.cat} changes it again"})
                    break
    # a mark only the uṣūl write (a ṣilah's small wāw / yāʾ, the imālah dot, the tas-hīl sign, the madd sign) that the farsh
    # text adds although the rāwī's uṣūl don't put it on Ḥafṣ's word: the text has an uṣūl reading baked in that is not his
    for mk, (name, words) in USUL_MARKS.items():
        df, du = _count(ftext, mk) - _count(hafs, mk), _count(uh.text or "", mk) - _count(hafs, mk)
        if df > 0 and du < df and not re.search(words, stated):
            out.append({"kind": "contradicts", "detail": f"the farsh text adds {name} that his uṣūl don't give here "
                                                        f"and the reading doesn't state"})
        elif df > 0 and du >= df and _count(uf.text or "", mk) > _count(uh.text or "", mk):
            out.append({"kind": "double", "detail": f"the farsh text already has {name} and the uṣūl add it again"})
    for r in uh.rules:
        if r.cat in catsF or r.cat == "farsh_feature":
            continue
        idx = _at(r, uh.slot)
        if idx:
            for i in idx:
                j = _to_base(UH, H, i)
                if j is not None and j in keepHF:
                    out.append({"kind": "contradicts", "detail": f"{r.cat} ({r.chosen}) changes Ḥafṣ's letter {j} "
                                                                f"({H[j]}); the farsh text keeps that letter but the rule is lost"})
                    break
        elif not r.text_visible and not changedF:
            out.append({"kind": "contradicts_feature", "detail": f"{r.cat} ({r.chosen}) is lost on the farsh word"})
        elif not r.text_visible:
            # the farsh changed the word's letters, so the rule's condition may no longer hold (a madd whose hamzah the
            # farsh drops): listed for reading, not a contradiction
            out.append({"kind": "feature_changed", "detail": f"{r.cat} ({r.chosen}) is not on the farsh word, whose letters "
                                                            f"the farsh changed"})
    return out


def farsh_vs_usul(suras: list[int]) -> dict:
    """Guard 3 over the sūrahs' data/farsh_text."""
    import yaml
    from mushaf_data.api import text_index
    from mushaf_data.farsh_features import group_key
    from mushaf_data.spine import projection, wid
    NoFarsh = _no_farsh_class()
    m, nf = NoFarsh(), NoFarsh()
    items, cache = [], {}
    ti = text_index()
    for slot, e in ti.items():
        su, ay, _ = wid(slot.rstrip("abcdefgh"))
        if su not in suras:
            continue
        ref = f"{su}:{ay}"
        for g in e["groups"]:
            if g.get("base") or not g.get("text"):
                continue
            for r in g["readers"]:
                if slot not in projection(r):
                    continue
                k = (r, ref, slot)
                if k not in cache:
                    nf.skip = {slot}
                    cache[k] = next((w for w in nf.read(r, ref, stop=False, marks=True) if w.slot == slot), None)
                uh = cache[k]
                try:
                    uf = next((w for w in m.read(r, ref, stop=False, marks=True, choice={f"farsh:{slot}": group_key(g)})
                               if w.slot == slot), None)
                except ValueError as ex:
                    items.append({"slot": slot, "rawi": r, "kind": "error", "detail": str(ex), "text": g["text"]})
                    continue
                if uh is None or uf is None:
                    continue
                for f in classify(e["hafs"], g["text"], uh, uf, " ".join(g.get("from") or []) + " " + (g.get("note") or "")):
                    items.append({"slot": slot, "rawi": r, "hafs": e["hafs"], "text": g["text"], "uh": uh.text, "uf": uf.text, **f})
    # Ḥafṣ's own imālah sign (U+06EA, مَجۡر۪ىٰهَا 11:41, his one imālah, a farsh of his) left in another rāwī's word: the rāwī's own
    # imālah replaces it (usul._imala), so where it stays he reads Ḥafṣ's farsh (batch 2; the mark comparison can't see it, Ḥafṣ's
    # word having it too)
    from mushaf_data.spine import words as spine_words
    from mushaf_data.ruwat import RUWAT
    for slot, h in spine_words().items():
        su, ay, _ = wid(slot.rstrip("abcdefgh"))
        if su in suras and "\u06ea" in h:
            for r in RUWAT:
                if r != "hafs" and slot in projection(r):
                    t = next((w.text for w in m.read(r, f"{su}:{ay}", stop=False) if w.slot == slot), None)
                    if t and "\u06ea" in t:
                        items.append({"slot": slot, "rawi": r, "hafs": h, "text": t, "uh": t, "uf": t, "kind": "contradicts",
                                      "detail": "Ḥafṣ's own imālah sign (U+06EA) in another rāwī's reading"})
    ex = explained_farsh()
    for x in items:
        x["explained"] = ex.get((x["slot"], x["rawi"], x["kind"]))
    # (a) is a group's property: every reader of the group restates (one rāwī whose idghām hides the farsh vowel is not)
    by_group: dict = {}
    for x in items:
        if x["kind"] == "restates":
            by_group.setdefault((x["slot"], x["text"]), set()).add(x["rawi"])
    for x in items:
        if x["kind"] == "restates":
            g = next(g for g in ti[x["slot"]]["groups"] if g.get("text") == x["text"] and x["rawi"] in g["readers"])
            if set(g["readers"]) & set(projection_readers(x["slot"])) - by_group[(x["slot"], x["text"])]:
                x["kind"] = "masked"
                x["detail"] = "the uṣūl hide the farsh difference for this rāwī (his group's other readers show it)"
    kinds = ("restates", "contradicts", "contradicts_feature", "double", "masked", "feature_changed", "error")
    return {"surahs": suras, "items": items,
            "counts": {k: {"all": sum(1 for x in items if x["kind"] == k),
                           "open": sum(1 for x in items if x["kind"] == k and not x["explained"]),
                           "places": len({x["slot"] for x in items if x["kind"] == k and not x["explained"]})} for k in kinds}}


def projection_readers(slot: str) -> list[str]:
    from mushaf_data.ruwat import RUWAT
    from mushaf_data.spine import projection
    return [r for r in RUWAT if slot in projection(r)]


def explained_farsh() -> dict[tuple[str, str, str], str]:
    import yaml
    from mushaf_data.paths import DATA
    f = DATA / "farsh_usul_explained.yaml"
    out = {}
    for g in (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None) or []:
        for s in g["slots"]:
            for r in g["ruwat"]:
                out[(s, r, g["kind"])] = f"{g['id']} ({', '.join(g['cite'])})"
    return out


# --- report -----------------------------------------------------------------------------------

def _w(x) -> str:
    return "—" if x is None else f"{x[0]}" + (f" (+{' / '.join(x[1])})" if x[1] else "")


def report(fr: dict | None, ud: list | None, fu: dict | None) -> str:
    L = []
    if fr is not None:
        L += [f"### Guard 1: the frozen sūrahs {fr['surahs'][0]}-{fr['surahs'][-1]} against {fr['base']} (tree {fr['base_tree']})", "",
              f"{fr['pairs']} (rāwī, sūrah) texts; hashes that differ: {len(fr['hashes_differ'])}"
              + (f" ({', '.join(fr['hashes_differ'][:40])})" if fr["hashes_differ"] else "")
              + f"; words changed: text {fr['counts']['text']}, other texts {fr['counts']['other texts']}, rules only {fr['counts']['rules']}.",
              f"Files changed since the base (data/, mushaf_data/): {len(fr['changed_files'])}"
              + (": " + ", ".join(fr["changed_files"]) if fr["changed_files"] else ""), ""]
        for c in fr["words"][:400]:
            L.append(f"- {c['rawi']} {c['slot']} ({c['what']}): {_w(c['old'])} → {_w(c['new'])}"
                     + (f"  rules {c['old'][2] if c['old'] else '—'} → {c['new'][2] if c['new'] else '—'}" if c["what"] == "rules" else "")
                     + f"  — {', '.join(c.get('cause', []))}")
        if len(fr["words"]) > 400:
            L.append(f"- … {len(fr['words']) - 400} more in the JSON")
        L.append("")
    if ud is not None:
        L += [f"### Guard 2: data/usul entries changed: {len(ud)}", ""]
        L += [f"- {x['category']} {x['entry']} ({x['change']}): cite {', '.join(map(str, x['cite'])) or '—'}" for x in ud]
        L.append("")
    if fu is not None:
        c = fu["counts"]
        L += [f"### Guard 3: farsh against uṣūl, sūrahs {', '.join(map(str, fu['surahs']))}", "",
              "| kind | (slot, rāwī) | explained | open | open places |", "|---|---|---|---|---|"]
        L += [f"| {k}{' (info)' if k in INFO else ''} | {v['all']} | {v['all'] - v['open']} | {v['open']} | {v['places']} |"
              for k, v in c.items()]
        L += ["", "(info: `masked`, the rāwī's uṣūl hide a difference his group's other readers show; `feature_changed`, a madd or "
              "other letterless rule gone because the farsh changed the letters it needs. Read, not findings.)"]
        L.append("")
        for k in c:
            op = [x for x in fu["items"] if x["kind"] == k and not x["explained"]]
            if not op:
                continue
            L += [f"#### {k} (open)", ""]
            by: dict = {}
            for x in op:
                by.setdefault((x["slot"], x.get("text"), x["detail"]), []).append(x["rawi"])
            for (s, t, d), rs in sorted(by.items(), key=lambda kv: _slot_key(kv[0][0])):
                x = next(y for y in op if y["slot"] == s and y.get("text") == t)
                L.append(f"- **{s}** {x.get('hafs', '')} → farsh {t}: {', '.join(rs)}: UH {x.get('uh')} / UF {x.get('uf')}: {d}")
            L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("_snap")
    s.add_argument("--root")
    s.add_argument("--out")
    s.add_argument("--jobs", type=int, default=1)
    s.add_argument("--pairs", nargs="+")
    for name in ("frozen", "usul", "farsh", "all"):
        p = sub.add_parser(name)
        p.add_argument("--surah", nargs="+", default=["1-9"])
        p.add_argument("--base", default="HEAD")
        p.add_argument("--out", default="")
        p.add_argument("--no-cache", action="store_true", help="read everything again (mushaf_data.cache: build/cache/)")
    a = ap.parse_args()
    if getattr(a, "no_cache", False):
        from mushaf_data import cache
        cache.enabled(False)
    if a.cmd == "_snap":
        _snap_main(a.root, a.pairs, a.out, a.jobs)
        return
    suras = _range(a.surah)
    fr = frozen(suras, a.base) if a.cmd in ("frozen", "all") else None
    ud = usul_diff(a.base) if a.cmd in ("usul", "all") else None
    fu = farsh_vs_usul(suras) if a.cmd in ("farsh", "all") else None
    text = report(fr, ud, fu)
    out = Path(a.out) if a.out else GUARD / f"{a.cmd}_{suras[0]}-{suras[-1]}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps({"frozen": fr, "usul": ud, "farsh": fu}, ensure_ascii=False, indent=1, default=str),
                                         encoding="utf-8")
    print(text[:3000])
    print(f"report: {out}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "_snap":
        i = sys.argv.index("--root")
        sys.path.insert(0, sys.argv[i + 1])
    main()
