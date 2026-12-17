"""The statements and relations files checked (docs/data.md, "statements/", "relations/"): they are edited by hand.

    python3 -m mushaf_model.validate      # every problem, one per line; exit 1 when there is one
    problems()                            # the same, as a list (tools/check.py runs it)

A problem: an unknown key or rule (keys.yaml), a value a key cannot take (its `values`; a table's: any of its keys'),
an unknown rāwī, a slot not on the spine, a lemma or tag that names nothing, a statement with no cite (kinds `fixed` and
`refile` excepted, and one whose `source` gives its pages), an unknown kind, selector or `when`, and two statements of
equal rank naming one rāwī on one site (statements.conflicts), and a value a place or lemma statement states that a statement
of the same selector rank shadows (`shadowed`). In the relations: an unknown rāwī or key, an `allowed`
row of the wrong length or with a value its key cannot take, a tag that names nothing. In zaid_letters.yaml
(`zaid_problems`, for the data's own directory or one that has the file): a word form with a candidate zāʾid letter
before a hamzah that the table does not list, and the table's own faults.
"""
from __future__ import annotations

import sys
from pathlib import Path

from .statements import DIR, Statements, _load_yaml, _name, conflicts, read_dir

KINDS = ("case", "listed", "fixed", "refile", "place", "elsewhere", "extra", "count")
NO_CITE = ("fixed", "refile")   # kinds that state no book's value: the first value, as Ḥafṣ; a key read as another


def _known_tag(t: str, tags: set) -> bool:
    """A tag base.py gives a word (base.TAGS; `imala:<class>` and the like by their prefix) or data/statements/tags.yaml."""
    from .base import TAGS
    return t in TAGS or t in tags or any(k.endswith(">") and t.startswith(k.split(":")[0] + ":") for k in TAGS)


def problems(path: Path = DIR, relations_dir: Path | None = None, conflicts_too: bool = True) -> list[str]:
    """What is wrong in the statements and relations files (module docstring); empty when nothing is."""
    from .relations import DIR as RDIR, read_dir as read_relations
    from .sources import RUWAT, slot_data, words
    sts, keys, lemmas = read_dir(path)
    tags = set(_load_yaml(path / "tags.yaml") or {})
    spine = set(words()) | {a["id"] for a in slot_data().get("added") or []}
    ruwat = set(RUWAT)
    tables = {}
    for k, v in keys.items():
        if v.get("listed"):
            tables.setdefault(v["listed"], set()).update(v.get("values") or [])
    out = []
    for lem, slots in (lemmas or {}).items():
        out += [f"lemmas.yaml {lem}: slot {s} is not on the spine" for s in slots or [] if s not in spine]
    for t, slots in (_load_yaml(path / "tags.yaml") or {}).items():
        out += [f"tags.yaml {t}: slot {s} is not on the spine" for s in slots or [] if s not in spine]
    for s in sts:
        name = _name(s)
        rule = str(s.get("rule", ""))
        if rule.startswith("table:"):
            voc = tables.get(rule[6:])
            if voc is None:
                out.append(f"{name}: rule {rule} is no key's `listed` table (keys.yaml)")
        elif rule not in keys:
            out.append(f"{name}: unknown key {rule!r} (keys.yaml)")
            voc = None
        else:
            voc = set(keys[rule].get("values") or []) or None
        if s.get("kind") not in KINDS:
            out.append(f"{name}: kind {s.get('kind')!r} is not one of {', '.join(KINDS)}")
        for r, vs in (s.get("values") or {}).items():
            if r != "default" and r not in ruwat:
                out.append(f"{name}: unknown rāwī {r!r}")
            if not vs:
                out.append(f"{name}: {r} has no value")
            elif voc is not None:
                out += [f"{name}: {r}: {v!r} is not a value of {rule} ({', '.join(sorted(voc))})" for v in vs if v not in voc]
        out += [f"{name}: `unread` names an unknown rāwī {r!r}" for r in s.get("unread") or {} if r not in ruwat]
        cite = s.get("cite") or []
        if isinstance(cite, dict):
            out += [f"{name}: cite names an unknown rāwī {r!r}" for r in cite if r != "default" and r not in ruwat]
            cite = [c for v in cite.values() for c in v or []]
        if not cite and not s.get("source") and s.get("kind") not in NO_CITE:
            out.append(f"{name}: no cite")
        w = s.get("where") or {}
        for k in w:
            if k not in ("place", "lemma", "tag"):
                out.append(f"{name}: selector {k!r} is not place, lemma or tag")
        out += [f"{name}: place {p} is not on the spine" for p in w.get("place") or [] if p not in spine]
        out += [f"{name}: lemma {x!r} is not in lemmas.yaml" for x in w.get("lemma") or [] if x not in (lemmas or {})]
        out += [f"{name}: tag {x!r} names no tag" for x in w.get("tag") or [] if not _known_tag(x, tags)]
        when = s.get("when") or {}
        if when and not (when.get("edition") in ("sughra", "kubra") or "option" in when):
            out.append(f"{name}: `when` {when} is neither an edition (sughra, kubra) nor an option")
    imps, eqs, srcs = read_relations(relations_dir or RDIR)

    def key_ok(k):
        return str(k).split("@")[0] in keys

    for r in imps + eqs:
        name = f"relations {r.get('id')}"
        out += [f"{name}: unknown rāwī {x!r}" for x in r.get("ruwat") or [] if x not in ruwat]
        for pos in r.get("over") or []:
            for k in ([pos["key"]] if "key" in pos else []) + list(pos.get("also") or []):
                if not key_ok(k):
                    out.append(f"{name}: unknown key {k!r}")
        for i, tup in enumerate(r.get("allowed") or []):
            over = r.get("over") or []
            if len(tup) != len(over):
                out.append(f"{name}: allowed row {i} has {len(tup)} values for {len(over)} positions")
                continue
            for v, pos in zip(tup, over):
                if "key" not in pos:
                    continue
                voc = set().union(*[set((keys.get(str(k).split("@")[0]) or {}).get("values") or [])
                                    for k in [pos["key"]] + list(pos.get("also") or [])])
                if voc and v not in voc:
                    out.append(f"{name}: {v!r} is not a value of {pos['key']}")
        out += [f"{name}: unknown key {k!r}" for k in list(r.get("keys") or []) + list(r.get("not_keys") or [])
                if not key_ok(k)]
        w = r.get("where") or {}
        out += [f"{name}: tag {x!r} names no tag" for x in list(w.get("tag") or []) + list(w.get("not_tag") or [])
                if not _known_tag(x, tags)]
    if conflicts_too:
        S = Statements(sts, keys, lemmas)
        out += conflicts(S, RUWAT) + shadowed(S, RUWAT)
    if path == DIR or (path / "zaid_letters.yaml").exists():
        out += zaid_problems(_load_yaml(path / "zaid_letters.yaml") if (path / "zaid_letters.yaml").exists() else None)
    return out


HAMZAHS = set("ءأإؤئٕٔ")


def candidate_forms() -> tuple[dict, set]:
    """({word form: written candidate letters}, {word forms with a madd letter before a hamzah}) of every word the
    model reads: the spine's and every farsh text's (waqf.word_form, waqf._written_prefix, waqf._madd_before)."""
    from .decode import decode
    from .sources import farsh_texts, words
    from . import waqf as Q
    texts = set(words().values()) | {g["text"] for e in farsh_texts().values() for g in e.get("groups") or []
                                     if g.get("text")}
    prefix, madd = {}, set()
    for t in texts:
        if not set(t) & HAMZAHS:
            continue
        try:
            cls = Q.clusters(decode(t))
        except Exception:   # (a text the decoder refuses is a variants.problems entry, not this table's)
            continue
        n = Q._written_prefix(cls)
        if n:
            prefix[Q.word_form(cls)] = n
        if any(c[0].hamzah is not None and Q._madd_before(cls, k) for k, c in enumerate(cls)):
            madd.add(Q.word_form(cls))
    return prefix, madd


def zaid_problems(table, forms: tuple | None = None) -> list[str]:
    """data/statements/zaid_letters.yaml against the words (`candidate_forms`, or `forms` given): a word form with
    letters of و ف ب ل ك س before a hamzah, or a madd letter before one, that the table does not list; a form listed
    twice or that no word has; a count above the letters written, a `zaid` count not all of them, a `root` count with no
    cite or not fewer than written."""
    if table is None:
        return ["zaid_letters.yaml: missing (read by mushaf_model/waqf.py)"]
    prefix, madd = forms or candidate_forms()
    p, m = table.get("prefix") or {}, table.get("madd") or {}
    zaid, root = p.get("zaid") or {}, p.get("root") or {}
    out = [f"zaid_letters.yaml prefix: {f} is in both zaid and root" for f in set(zaid) & set(root)]
    for f, n in sorted(prefix.items()):
        if f not in zaid and f not in root:
            out.append(f"zaid_letters.yaml prefix: {f} ({n} letters before a hamzah) is not listed")
    for f, n in sorted(zaid.items()):
        if f not in prefix:
            out.append(f"zaid_letters.yaml prefix: {f} is no word's form")
        elif n != prefix[f]:
            out.append(f"zaid_letters.yaml prefix: {f}: zaid {n}, but {prefix[f]} letters are written (fewer: `root`)")
    for f, e in sorted(root.items()):
        n = (e or {}).get("zaid")
        if f not in prefix:
            out.append(f"zaid_letters.yaml prefix: {f} is no word's form")
        elif not isinstance(n, int) or not 0 <= n < prefix[f]:
            out.append(f"zaid_letters.yaml prefix root: {f}: zaid {n!r}, not fewer than the {prefix[f]} written")
        if not (e or {}).get("cite"):
            out.append(f"zaid_letters.yaml prefix root: {f}: no cite")
    mz, ma = set(m.get("zaid") or ()), set(m.get("asli") or ())
    out += [f"zaid_letters.yaml madd: {f} is in both zaid and asli" for f in sorted(mz & ma)]
    out += [f"zaid_letters.yaml madd: {f} (a madd letter before a hamzah) is not listed" for f in sorted(madd - mz - ma)]
    out += [f"zaid_letters.yaml madd: {f} is no word's form" for f in sorted((mz | ma) - madd)]
    if not p.get("cite") or not m.get("cite"):
        out.append("zaid_letters.yaml: prefix or madd has no cite")
    return out


def shadowed(S: Statements, ruwat) -> list[str]:
    """Every value a place or lemma statement gives a rāwī at a site that is never read: a statement of the same
    selector rank and the same `when` wins there (its rule the key, where the shadowed one's is the key's table) and
    does not offer the value (an edition's or option's statement replacing another is meant, and not named). (Warsh's third wajh at 2:31:12 was stated by a listed statement and dropped this way.)"""
    out = set()
    for k, p in sorted(S.sites()):
        for ed in ("sughra", "kubra"):
            base = S._read_as(k, p)
            cands = [(rank, s) for rank, s in S._candidates(base, p, frozenset(), ed, ()) if rank[0] > 0]
            if len(cands) < 2:
                continue
            for r in ruwat:
                named = [(rank, s, v) for rank, s in cands if (v := S._vals(s, r, base))]
                if len(named) < 2:
                    continue
                top = max(x[0] for x in named)
                win = next(x for x in named if x[0] == top)
                for rank, s, vals in named:
                    lost = [v for v in vals if v not in win[2]]
                    if rank != top and rank[0] == top[0] and rank[2] == top[2] and lost:
                        out.add(f"{p} {r} {base}: {_name(s)} states {', '.join(lost)}, never read ({_name(win[1])} wins)")
    return sorted(out)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Check data/statements and data/relations.")
    ap.parse_args(argv)
    bad = problems()
    for m in bad:
        print(m)
    print(f"data/statements, data/relations: {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
