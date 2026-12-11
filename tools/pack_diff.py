"""Stage 2 of the engine swap (docs/usul-model.md §8): the packs built from the old engine and from the model
(`render.pack --engine old|model --out DIR build`) compared page by page and rāwī by rāwī, at the level of what a pack
holds, each difference named by stage 1's reasons or reported (exit 1).

    python3 tools/pack_diff.py                                  # build/stage2/pack_old against build/stage2/pack_model
    python3 tools/pack_diff.py --rawi warsh,hisham --pages 590-604 --jobs 2

What is compared (render.pack's docstring says what each part is):

  view      the page view in pack form: its fields, its lines and non-word items, and per word item its fields (text,
            hafs, pause, farsh, diff, ...), its rule rows (by owner, category and rank among the owner's rules of
            that category, so that a row added before another does not renumber it), their order, its marks (per rule,
            the code-point ranges), bars and notes
  keys      each key's presence, kind, values in order (the waqf key: its labels), and the order of the keys both have
  tied, as_base, constraints (by id: presence, cats, rows, cite)
  var       per word, its item under every choice a table of either pack names (the client's lookup: render.pack
            `indices`, the table's entry or the default item). A choice one pack's constraints refuse and the other's
            take is one difference `refused` (there the reader gets the refusal, not a page); a choice both refuse,
            the items of the first assignment of the constraint partners both packs take (`fill_both`)
  catalogue options/{rawi}.json, key by key and field by field, and its tied and constraints parts (on a run of
            pages 1-604 only: it is made from every page)
  index     the pages each bundle holds (the same)

Every difference is named by the reasons of stage 1 (tools/model_parity.py, through tools/facade_parity.py's call
comparisons), never by a rule of this file: the page's span is compared by both engines as stage 1 compares it
(render.page.page_span: `read(rawi, ref, stop, marks=True)`, `read("hafs", ...)` over the same span, `prepare`,
`choices`, `farsh_texts`, `stop_word`), and a pack difference takes the reason of the stage-1 difference it comes
from: the same word (or the rule's owner) and a kind that makes that part of the pack (ASPECT_KINDS). A var item
difference takes the reason of the stage-1 difference under that choice (the read of the choice; where both engines
refuse it, the first assignment of the page's constraint partners both accept, as render.pack.fill reads it), or of
the default's where the item differs exactly as the default item does (`carried`). Pack-level differences (keys,
tied, constraints) take the reason of the `prepare` / `choices` / `stop_word` difference of that key; the catalogue's
the reasons of its key's page differences.

A pack difference with no stage-1 difference to come from is `unpredicted`; one whose stage-1 difference has no
reason is `unnamed`: both exit 1. Stage 1's own differences on the page that the pack would show (VISIBLE) and no pack
difference used are listed as `predicted, not in the packs` (the other direction of the prediction).

Output under build/stage2/diff/: summary.txt (per reason: count, ruwāt, pages; the prediction table), pages/pNNN.txt
(every difference on the page, per rāwī), diff.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import facade_parity as FP  # noqa: E402
import model_parity as MP  # noqa: E402

OLD = ROOT / "build" / "stage2" / "pack_old"
NEW = ROOT / "build" / "stage2" / "pack_model"
OUT = ROOT / "build" / "stage2" / "diff"
LAYOUT = "madinah15"
SHOW = 200   # characters of a value kept in the listings

WORD = "word.*"   # any word-field kind of a stage-1 read difference
RULE_ROW = ("rule old only", "rule new only")
RANK = "rule order (same category)"   # a stage-1 rule order whose old list has the category twice: the rows of one
#                                       category swapped, which the pack shows as their ranks' parts swapped
# pack aspect → the stage-1 differences it can come from: (call, where, kinds, same category?); `where` "slot" is the
# word item's slot, "owner" the rule's owner word
ASPECT_KINDS = {
    "word": [("read", "slot", (WORD,), False), ("read hafs", "slot", (WORD,), False)],
    "word.farsh": [("read", "slot", (WORD, "rule.at", "rule.chosen") + RULE_ROW, False),
                   ("read hafs", "slot", (WORD,), False), ("key", "farsh", (), False)],
    "word.diff": [("read", "slot", (WORD, "rule.at", "rule.chosen") + RULE_ROW, False),
                  ("read hafs", "slot", (WORD,) + RULE_ROW + ("rule.chosen",), False)],
    "rule-": [("read", "owner", ("rule old only",), True)],
    "rule+": [("read", "owner", ("rule new only",), True)],
    "rule.wajh": [("read", "owner", ("rule.chosen", RANK), True)],
    "rule.text_visible": [("read", "owner", ("rule.text_visible", RANK), True)],
    "rule.differs": [("read", "owner", ("rule.chosen", RANK) + RULE_ROW, True),
                     ("read hafs", "owner", ("rule.chosen",) + RULE_ROW, True)],
    "rule.placed": [("read", "owner", ("rule.at", RANK), True), ("read", "slot", (WORD,), False)],
    "rule.off_page": [("read", "owner", ("rule.at", RANK), True)],
    "rule order": [("read", "owner", ("rule order",), False)],
    "mark": [("read", "owner", ("rule.at", "rule.chosen", "rule.text_visible", RANK) + RULE_ROW, True),
             ("read", "slot", (WORD,), False)],
    "bar": [("read", "owner", ("rule.at", "rule.chosen", "rule.text_visible", RANK) + RULE_ROW, True),
            ("read hafs", "owner", ("rule.chosen",) + RULE_ROW, True), ("read", "slot", (WORD,), False)],
    "note": [("read", "owner", ("rule.at", "rule.chosen", RANK) + RULE_ROW, True), ("read", "slot", (WORD,), False)],
    "item.empty": [("read hafs", "slot", (WORD,), False), ("read", "slot", (WORD,), False)],
}
# stage-1 differences the pack shows (the other direction): kinds of the default read and Ḥafṣ's read at a slot of
# the page, and the key-level ones
VISIBLE = {"read": ("word.text", "rule.chosen", "rule.text_visible", "rule.at", "rule order") + RULE_ROW,
           "read hafs": ("word.text",)}


# --- loading ---------------------------------------------------------------------------------------------------------

def load_packs(root: Path, rawi: str) -> dict[int, dict]:
    out = {}
    for f in sorted((root / LAYOUT / rawi).glob("*.json")):
        b = json.loads(f.read_text(encoding="utf-8"))
        out.update({int(p): pk for p, pk in b["pages"].items()})
    return out


def load_catalogue(root: Path, rawi: str) -> dict | None:
    f = root / "options" / f"{rawi}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


# --- the pack's items under a choice (render.pack's client lookup) ---------------------------------------------------

def items_at(pack: dict, choice: dict) -> dict[str, dict]:
    """slot → the word item the client gives under `choice` (render.pack.resolve's lookup, before numbering). A key
    the page lacks is left out of the choice (the client ignores it); a wajh the page's key lacks raises ValueError."""
    from render import pack as RP
    names = {k for k, _, _ in pack["keys"]}
    ix = RP.indices(pack, {k: v for k, v in choice.items() if k in names})
    out = {}
    for ln in pack["view"]["lines"]:
        for it in ln.get("items", []):
            if it["t"] != "word":
                continue
            if it["slot"] in pack["var"]:
                deps, table = pack["var"][it["slot"]]
                it = table.get(".".join(str(ix[d]) for d in deps), it)
            out[it["slot"]] = it
    return out


def refused(pack: dict, choice: dict) -> list[str]:
    """The constraints of the page that refuse `choice` (render.pack `violated`; the client's Refused)."""
    from render import pack as RP
    names = {k for k, _, _ in pack["keys"]}
    return RP.violated(pack, RP.indices(pack, {k: v for k, v in choice.items() if k in names}))


def fill_both(O: dict, N: dict, choice: dict) -> dict | None:
    """`choice` with the first assignment of the constraint partners (render.pack `_bases`, the old pack's partners,
    then the model's) that neither pack refuses, as stage 1 reads a choice both engines refuse; None if none."""
    from render import pack as RP
    for pk in (O, N):
        pos = {k[0]: i for i, k in enumerate(pk["keys"])}
        fixed = {pos[k]: pk["keys"][pos[k]][1].index(v) for k, v in choice.items()
                 if k in pos and v in pk["keys"][pos[k]][1]}
        shim = SimpleNamespace(keys=pk["keys"], tied=pk["tied"], constraints=pk["constraints"], as_base=pk["as_base"])
        for n, b in enumerate(RP._bases(shim, fixed)):
            if n >= 32:
                break
            ch = {**choice, **{pk["keys"][i][0]: pk["keys"][i][1][j] for i, j in b.items()}}
            if not refused(O, ch) and not refused(N, ch):
                return ch
    return None


def var_choices(pack: dict) -> list[dict]:
    """Every choice a var table of the pack names (its non-default wujūh), one per distinct choice."""
    seen = {}
    for deps, table in pack["var"].values():
        for combo in table:
            ch = {pack["keys"][d][0]: pack["keys"][d][1][int(j)] for d, j in zip(deps, combo.split(".")) if int(j)}
            seen.setdefault(json.dumps(ch, sort_keys=True, ensure_ascii=False), ch)
    return list(seen.values())


def rule_names(items: dict[str, dict]) -> dict[str, tuple]:
    """A pack rule id ("{slot}#{k}") → (owner, category, rank among the owner's rules of that category)."""
    out = {}
    for s, it in items.items():
        seen = Counter()
        for k, r in enumerate(it.get("rules", [])):
            owner = r.get("slot", s)
            out[f"{s}#{k}"] = (owner, r["cat"], seen[(owner, r["cat"])])
            seen[(owner, r["cat"])] += 1
    return out


def _short(x) -> str:
    s = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True)
    return s if len(s) <= SHOW else s[:SHOW] + "…"


def item_delta(a: dict, b: dict, na: dict, nb: dict) -> list[tuple]:
    """The differences of one word item: [(aspect, owner, cat, old, new)]; `na`, `nb`: rule_names of each side."""
    out = []
    slot = a["slot"]
    for k in sorted((set(a) | set(b)) - {"rules", "marks", "bars", "notes"}):
        if a.get(k) != b.get(k):
            out.append((f"word.{k}", slot, None, a.get(k), b.get(k)))

    def rows(it):
        seen, d, order = Counter(), {}, []
        for r in it.get("rules", []):
            owner = r.get("slot", slot)
            key = (owner, r["cat"], seen[(owner, r["cat"])])
            seen[(owner, r["cat"])] += 1
            d[key] = {k: v for k, v in r.items() if k != "slot"}
            order.append(key)
        return d, order
    ra, oa = rows(a)
    rb, ob = rows(b)
    for key in ra:
        if key not in rb:
            out.append(("rule-", key[0], key[1], ra[key], None))
    for key in rb:
        if key not in ra:
            out.append(("rule+", key[0], key[1], None, rb[key]))
    for key in ra:
        if key in rb:
            for f in sorted(set(ra[key]) | set(rb[key])):
                if ra[key].get(f) != rb[key].get(f):
                    out.append((f"rule.{f}", key[0], key[1], ra[key].get(f), rb[key].get(f)))
    ca, cb = [k for k in oa if k in rb], [k for k in ob if k in ra]
    if ca != cb:
        out.append(("rule order", slot, None, [k[1] for k in ca], [k[1] for k in cb]))

    def nm(names, ref):
        return names.get(ref, ("?", ref, 0))
    ma, mb = defaultdict(list), defaultdict(list)
    for m in a.get("marks", []):
        ma[nm(na, m["rule"])].append(m["cp"])
    for m in b.get("marks", []):
        mb[nm(nb, m["rule"])].append(m["cp"])
    for key in sorted(set(ma) | set(mb), key=str):
        if ma.get(key) != mb.get(key):
            out.append(("mark", key[0], key[1], ma.get(key), mb.get(key)))
    ba, bb = Counter(nm(na, x) for x in a.get("bars", [])), Counter(nm(nb, x) for x in b.get("bars", []))
    for key in sorted(set(ba) | set(bb), key=str):
        if ba[key] != bb[key]:
            out.append(("bar", key[0], key[1], ba[key], bb[key]))

    def notes(it, names):
        return Counter(json.dumps({**n, "rule": nm(names, n["rule"])}, sort_keys=True, ensure_ascii=False)
                       for n in it.get("notes", []))
    xa, xb = notes(a, na), notes(b, nb)
    for n in sorted(set(xa) | set(xb)):
        if xa[n] != xb[n]:
            owner, cat, _ = json.loads(n)["rule"]
            out.append(("note", owner, cat, xa[n], xb[n]))
    return out


def skeleton(pack: dict) -> list:
    """The view without its word items' contents: its fields, its lines and non-word items, the word slots."""
    v = pack["view"]
    return [{k: x for k, x in v.items() if k != "lines"},
            [{**ln, "items": [{"t": "word", "slot": it["slot"]} if it["t"] == "word" else it for it in ln["items"]]}
             if "items" in ln else ln for ln in v["lines"]]]


# --- stage 1 on the page's span --------------------------------------------------------------------------------------

class Stage1:
    """Stage 1's comparisons of one page's span (render.page.page_span), computed when first needed: the default read
    and the read of a choice, Ḥafṣ's read over the span, and the key-level calls."""

    def __init__(self, m, F, rawi: str, page: int, old_pack: dict):
        from render import page as P
        self.m, self.F, self.rawi, self.page, self.pack = m, F, rawi, page, old_pack
        self.ref, self.stop = P.page_span(rawi, P.page_lines(page))
        self._reads: dict[str, list] = {}
        self._keys = None
        self._hafs = None
        self.used: set[int] = set()   # ids of the stage-1 differences a pack difference took (or could take)

    def read(self, choice: dict) -> tuple[list, str | None]:
        """(the read differences under `choice`, a refusal note). Both refusing: the first assignment of the page's
        constraint partners (render.pack._bases over the old pack's keys) both read."""
        k = json.dumps(choice, sort_keys=True, ensure_ascii=False)
        if k not in self._reads:
            self._reads[k] = self._read(choice)
        return self._reads[k]

    def _read(self, choice):
        from render import pack as RP
        cnt = Counter()
        d = FP.read_diff(self.m, self.F, self.rawi, self.ref, self.stop, choice or None, marks=True, cnt=cnt)
        if not cnt["read refused"]:
            return d, None
        pk = self.pack
        pos = {k[0]: i for i, k in enumerate(pk["keys"])}
        fixed = {pos[k]: pk["keys"][pos[k]][1].index(v) for k, v in choice.items()
                 if k in pos and v in pk["keys"][pos[k]][1]}
        shim = SimpleNamespace(keys=pk["keys"], tied=pk["tied"], constraints=pk["constraints"], as_base=pk["as_base"])
        for n, b in enumerate(RP._bases(shim, fixed)):
            if n >= 32:
                break
            ch = {**choice, **{pk["keys"][i][0]: pk["keys"][i][1][j] for i, j in b.items()}}
            if ch == choice:
                continue
            cnt = Counter()
            d = FP.read_diff(self.m, self.F, self.rawi, self.ref, self.stop, ch, marks=True, cnt=cnt)
            if not cnt["read refused"]:
                return d, f"read with {_short(ch)}"
        return [], "both engines refuse it"

    def hafs(self) -> list:
        if self._hafs is None:
            self._hafs = [] if self.rawi == "hafs" else \
                FP.read_diff(self.m, self.F, "hafs", self.ref, self.stop, marks=False, cnt=Counter(), call="read hafs")
        return self._hafs

    def keys(self) -> dict:
        """The key-level differences: {"key": {name: reason}, "values": {name: reason}, "order": [reasons], "tied":
        [reasons], "waqf": [reasons], "stop": [reasons], "all": [the differences]}."""
        if self._keys is None:
            m, F, r, ref, stop = self.m, self.F, self.rawi, self.ref, self.stop
            prep = FP.prepare_diff(m, F, r, ref, stop, cnt=Counter())
            ch = FP.choices_call_diff(m, F, r, ref, stop, prep, cnt=Counter())
            sl = F.prepare(r, ref, stop).slots
            ft = FP.farsh_texts_diff(m, F, r, [s for s in sl if F.farsh_texts(r, s) or m.farsh_texts(r, s)],
                                     cnt=Counter())
            sw = FP.stop_word_diff(m, F, r, ref, stop, cnt=Counter(), given=False)
            K = {"key": {}, "values": {}, "order": [], "tied": [], "waqf": [], "stop": [], "all": prep + ch + ft + sw}
            for d in prep + ch:
                kind = d[2]
                if kind.startswith("key "):
                    K["key"].setdefault(d[3], d)
                elif kind in ("values", "farsh options"):
                    K["values"].setdefault(d[3], d)
                elif kind.startswith("order"):
                    K["order"].append(d)
                elif kind == "tied":
                    K["tied"].append(d)
                elif kind == "waqf labels":
                    K["waqf"].append(d)
            for d in ft:
                K["values"].setdefault(f"farsh:{d[3]}", d)
            K["stop"] = sw
            self._keys = K
        return self._keys

    # -- naming ---------------------------------------------------------------------------------------------------

    def name_item(self, aspect: str, slot: str, owner: str, cat, choice: dict) -> tuple[str | None, str]:
        """(reason, how) of a word item difference under `choice` ({}: the default view)."""
        reads, note = self.read(choice)
        pats = ASPECT_KINDS.get(aspect) or ASPECT_KINDS["word"]   # (word.text, word.hafs, word.pause, ...)
        found = []
        for call, where, kinds, same_cat in pats:
            if call == "key":
                d = self.keys()["values"].get(f"farsh:{slot}") or self.keys()["key"].get(f"farsh:{slot}")
                if d is not None:
                    found.append(d)
                continue
            at = slot if where == "slot" else owner
            src = reads if call == "read" else self.hafs()
            for d in src:
                if d[3] != at:
                    continue
                if d[2] == "rule order":   # (its cat is None: the category is in its old list)
                    if RANK in kinds and same_cat and (d[5] or []).count(cat) > 1:
                        found.append(d)
                    elif "rule order" in kinds:
                        found.append(d)
                    continue
                if same_cat and d[4] != cat:
                    continue
                if any(d[2] == k or (k == WORD and d[2].startswith("word.")) for k in kinds):
                    found.append(d)
        for d in found:
            self.used.add(id(d))
        named = [d[0] for d in found if d[0]]
        if named:
            return named[0], "named"
        if found:
            return None, "unnamed"
        return None, "unpredicted" + (f" ({note})" if note else "")

    def name_refusal(self, choice: dict) -> tuple[str | None, str]:
        """(reason, how) of a choice one pack refuses and the other takes: stage 1's refusal of it by one engine."""
        reads, _ = self.read(choice)
        found = [d for d in reads if d[2] == "refusal"]
        for d in found:
            self.used.add(id(d))
        named = [d[0] for d in found if d[0]]
        if named:
            return named[0], "named"
        return (None, "unnamed") if found else (None, "unpredicted")

    def name_key(self, aspect: str, key: str | None, one_only: dict) -> tuple[str | None, str]:
        """(reason, how) of a key-level difference; `one_only`: key → its membership reason (keys in one pack)."""
        K = self.keys()
        found = []
        if aspect in ("key-", "key+"):
            d = K["key"].get(key)
            found += [d] if d else []
            if key == "waqf":
                found += K["waqf"] + K["stop"]
        elif aspect == "key.values":
            found += [K["values"][key]] if key in K["values"] else []
            if key == "waqf":
                found += K["waqf"]
        elif aspect == "key order":
            found += K["order"]
        elif aspect == "tied":
            found += K["tied"]
        elif aspect in ("constraint-", "constraint+", "constraint"):
            found += K["waqf"] + K["stop"] if "waqf" in (key or ()) else []
            found += [K["values"][c] for c in (key or ()) if c in K["values"]]
        for d in found:
            self.used.add(id(d))
        named = [d[0] for d in found if d and d[0]]
        if named:
            return named[0], "named"
        if aspect in ("tied", "as_base", "constraint-", "constraint+", "constraint") and one_only:
            return one_only[sorted(one_only)[0]], "named (a key in one pack only)"
        if found:
            return None, "unnamed"
        return None, "unpredicted"

    def predicted(self, slots: set[str]) -> list[tuple]:
        """Stage 1's default differences the pack would show (VISIBLE, at the page's word slots; the key-level ones)."""
        out = []
        for d in self.read({})[0]:
            if d[2] in VISIBLE["read"] and d[3] in slots:
                out.append(d)
        for d in self.hafs():
            if d[2] in VISIBLE["read hafs"] and d[3] in slots:
                out.append(d)
        K = self.keys()
        out += list(K["key"].values()) + list(K["values"].values()) + K["order"] + K["tied"] + K["waqf"]
        return out


# --- one page ---------------------------------------------------------------------------------------------------------

def page_diff(S: Stage1, O: dict, N: dict) -> list[dict]:
    """Every difference of one page pack, named (`S`: stage 1 on the page; O, N: the old and the model's packs)."""
    out = []

    def add(where, aspect, slot, owner, cat, a, b, why):
        reason, how = why
        out.append({"choice": where, "aspect": aspect, "slot": slot, "owner": owner, "cat": cat,
                    "old": _short(a), "new": _short(b), "reason": reason, "how": how})

    # keys
    ko = {k: (w, kind) for k, w, kind in O["keys"]}
    kn = {k: (w, kind) for k, w, kind in N["keys"]}
    one = {}
    for k in ko:
        if k not in kn:
            one[k] = S.name_key("key-", k, {})
            add("default", "key-", None, None, k, ko[k], None, one[k])
    for k in kn:
        if k not in ko:
            one[k] = S.name_key("key+", k, {})
            add("default", "key+", None, None, k, None, kn[k], one[k])
    for k in ko:
        if k in kn and ko[k] != kn[k]:
            asp = "key.values" if ko[k][1] == kn[k][1] else "key.kind"
            add("default", asp, None, None, k, ko[k], kn[k], S.name_key(asp, k, {}))
    ao, an = [k for k in ko if k in kn], [k for k in kn if k in ko]
    if ao != an:
        add("default", "key order", None, None, None, ao, an, S.name_key("key order", None, {}))
    one_r = {k: v[0] for k, v in one.items() if v[0]}

    def touching(*ks):
        return {k: one_r[k] for k in ks if k in one_r}
    for k in sorted(set(O["tied"]) | set(N["tied"])):
        if O["tied"].get(k) != N["tied"].get(k):
            add("default", "tied", None, None, k, O["tied"].get(k), N["tied"].get(k),
                S.name_key("tied", k, touching(k, O["tied"].get(k), N["tied"].get(k))))
    for k in sorted(set(O["as_base"]) | set(N["as_base"])):
        if O["as_base"].get(k) != N["as_base"].get(k):
            t = touching(k)
            add("default", "as_base", None, None, k, O["as_base"].get(k), N["as_base"].get(k),
                (t[k], "named (a key in one pack only)") if t else (None, "unpredicted"))
    co = {c["id"]: c for c in O["constraints"]}
    cn = {c["id"]: c for c in N["constraints"]}

    def suppliers(c, pk):
        names = [k for k, _, _ in pk["keys"]]
        return [k for cat in c["cats"] for k in ([cat] if cat in names else
                                                  [x for x in names if pk["as_base"].get(x) == cat][:1])]
    for i in sorted(set(co) | set(cn), key=str):
        a, b = co.get(i), cn.get(i)
        if a == b:
            continue
        c = a or b
        sup = suppliers(c, O) + suppliers(c, N) + list(c["cats"])
        asp = "constraint-" if b is None else "constraint+" if a is None else "constraint"
        add("default", asp, None, None, i, a, b, S.name_key(asp, tuple(c["cats"]), touching(*sup)))

    # the view: its skeleton, then the word items
    so, sn = skeleton(O), skeleton(N)
    if so[0] != sn[0]:
        for k in sorted(set(so[0]) | set(sn[0])):
            if so[0].get(k) != sn[0].get(k):
                add("default", "view", None, None, k, so[0].get(k), sn[0].get(k), (None, "unpredicted"))
    if so[1] != sn[1]:
        for lo, ln in zip(so[1], sn[1]):
            if lo == ln:
                continue
            io, inn = lo.get("items", []), ln.get("items", [])
            if {k: v for k, v in lo.items() if k != "items"} != {k: v for k, v in ln.items() if k != "items"} \
                    or [(x["t"], x.get("slot")) for x in io] != [(x["t"], x.get("slot")) for x in inn]:
                add("default", "line", None, None, lo.get("n"), _short(lo), _short(ln), (None, "unpredicted"))
                continue
            for x, y in zip(io, inn):
                if x != y:
                    asp = "item.empty" if x["t"] == "empty" else f"item.{x['t']}"
                    why = S.name_item(asp, x.get("slot"), x.get("slot"), None, {}) if x["t"] == "empty" \
                        else (None, "unpredicted")
                    add("default", asp, x.get("slot"), x.get("slot"), None, x, y, why)
        if len(so[1]) != len(sn[1]):
            add("default", "line", None, None, None, len(so[1]), len(sn[1]), (None, "unpredicted"))

    io, inn = items_at(O, {}), items_at(N, {})
    nao, nan = rule_names(io), rule_names(inn)
    if set(io) != set(inn):
        add("default", "word slots", None, None, None, sorted(set(io) - set(inn)), sorted(set(inn) - set(io)),
            (None, "unpredicted"))
    base_delta: dict[str, dict[str, tuple]] = {}   # slot → {a difference of its default item: (reason, how)}
    for s in io:
        if s in inn and io[s] != inn[s]:
            for asp, owner, cat, a, b in item_delta(io[s], inn[s], nao, nan):
                why = S.name_item(asp, s, owner, cat, {})
                add("default", asp, s, owner, cat, a, b, why)
                base_delta.setdefault(s, {})[_sig(asp, owner, cat, a, b)] = why

    # var: every choice either pack's tables name
    seen = {}
    for ch in var_choices(O) + var_choices(N):
        seen.setdefault(json.dumps(ch, sort_keys=True, ensure_ascii=False), ch)
    for key, ch in seen.items():
        try:
            xo = items_at(O, ch)
            xn = items_at(N, ch)
        except ValueError as e:
            k = next((k for k in ch if k in ko and k in kn and ko[k] != kn[k]), None)
            add(key, "choice", None, None, k, str(e), None,
                (S.name_key("key.values", k, {}) if k else (None, "unpredicted")))
            continue
        ro, rn = refused(O, ch), refused(N, ch)
        if bool(ro) != bool(rn):   # one pack refuses it: the reader gets the refusal there, not a page
            add(key, "refused", None, None, ",".join(ro or rn), ro or None, rn or None, S.name_refusal(ch))
            continue
        if ro:   # both refuse it: the items of the first assignment both take (the read stage 1 names them by)
            ch = fill_both(O, N, ch)
            if ch is None:
                continue   # (no page of either pack under it)
            xo, xn = items_at(O, ch), items_at(N, ch)
        no, nn = rule_names(xo), rule_names(xn)
        for s in xo:
            if s not in xn or xo[s] == xn[s] or (xo[s] is io.get(s) and xn[s] is inn.get(s)):
                continue
            for asp, owner, cat, a, b in item_delta(xo[s], xn[s], no, nn):
                w0 = base_delta.get(s, {}).get(_sig(asp, owner, cat, a, b))
                if w0 is not None:   # the default item's own difference, carried into the choice's item
                    add(key, asp, s, owner, cat, a, b, (w0[0], "carried" if w0[0] else w0[1]))
                else:
                    add(key, asp, s, owner, cat, a, b, S.name_item(asp, s, owner, cat, ch))
    return out


def _sig(*x) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


def predicted_absent(S: Stage1, O: dict, N: dict) -> list[tuple]:
    slots = set(items_at(O, {})) | set(items_at(N, {}))
    return [d for d in S.predicted(slots) if id(d) not in S.used]


# --- the catalogue ----------------------------------------------------------------------------------------------------

def _strip(v, gone: frozenset):
    """`v` without the pages in `gone` (a page number in a list, an entry {"page": …})."""
    if isinstance(v, list):
        return [_strip(x, gone) for x in v if not (isinstance(x, int) and x in gone)
                and not (isinstance(x, dict) and x.get("page") in gone)]
    if isinstance(v, dict):
        return {k: _strip(x, gone) for k, x in v.items()}
    return v


# Stage 3 (docs/history-usul-model.md, "Stage 3"): the model build writes the catalogue's `constraints` part and its `relations`
# field from data/relations (render/validity.py). A catalogue difference there is named STAGE3 when the new catalogue's
# part is exactly what render.validity writes from the relation now (the restatement: a stop row over the derivation's
# field, a `cond` carried by keys, the rows the relation does not hold left out of `not_evaluated`, the new field), and
# an entry's `binds` are the old catalogue's; anything else stays unpredicted.
STAGE3 = "stage3:relation"
STAGE3_TEXT = ("the catalogue's constraint part and `relations` field written from data/relations (render/validity.py): "
               "a stop row over the derivation's field, a cond carried by keys, `not_evaluated` the relation's, the whole "
               "reading's rows")


def _stage3(b: dict) -> dict | None:
    """What render.validity writes for the new catalogue's rāwī: {"enforced": {id: entry}, "rest": {...}, "relations"}
    (binds taken from `b` itself; compared apart)."""
    if not b.get("rawi") or "relations" not in b:
        return None
    from render import validity
    binds = {c["id"]: c.get("binds", []) for c in b["constraints"]["enforced"]}
    part = validity.catalogue_constraints(b["rawi"], binds, b["constraints"].get("rule"), b["constraints"].get("whole"))
    return {"enforced": {c["id"]: c for c in part["enforced"]},
            "rest": {k: v for k, v in part.items() if k != "enforced"},
            "relations": validity.reading(b["rawi"], b["keys"])}


def catalogue_diff(a: dict | None, b: dict | None, key_reasons: dict[str, Counter],
                   gone: frozenset = frozenset()) -> list[dict]:
    """The options catalogue of one rāwī: each key's presence and fields, and the tied and constraints parts. A
    difference takes the most frequent reason of its key's page differences (`key_reasons`: key → Counter of
    reasons, from keys, ties, var choices and rule rows of the key's category; a place key's `word`, from the text
    differences at its slot); with none it is unpredicted. One that goes once the pages one build lacks (`gone`) are
    left out is `missing page` (not named: the build's error is the finding)."""
    from render.pack import _place
    out = []

    def add(aspect, key, x, y, why):
        how = "named" if why else "missing page" if gone and _strip(x, gone) == _strip(y, gone) else "unpredicted"
        out.append({"choice": "catalogue", "aspect": aspect, "slot": None, "owner": None, "cat": key,
                    "old": _short(x), "new": _short(y), "reason": why, "how": how})

    def why(key, field=None):
        if not key:
            return None
        if field == "word":
            c = key_reasons.get(f"@{_place(key)}")
        else:
            c = key_reasons.get(key) or key_reasons.get(key.split("@")[0])
        return c.most_common(1)[0][0] if c else None
    if a is None or b is None:
        add("catalogue", None, a is not None, b is not None, None)
        return out
    ka, kb = {k["key"]: k for k in a["keys"]}, {k["key"]: k for k in b["keys"]}
    for k in sorted(set(ka) | set(kb)):
        if k not in kb:
            add("catalogue key-", k, ka[k].get("pages"), [], why(k))
        elif k not in ka:
            add("catalogue key+", k, [], kb[k].get("pages"), why(k))
        else:
            for f in sorted(set(ka[k]) | set(kb[k])):
                if ka[k].get(f) != kb[k].get(f):
                    add(f"catalogue.{f}", k, ka[k].get(f), kb[k].get(f), why(k, f))
    if [k["key"] for k in a["keys"] if k["key"] in kb] != [k["key"] for k in b["keys"] if k["key"] in ka]:
        add("catalogue key order", None, None, None, None)
    for k in sorted(set(a["tied"]) | set(b["tied"])):
        if a["tied"].get(k) != b["tied"].get(k):
            add("catalogue tied", k, a["tied"].get(k), b["tied"].get(k), why(k))
    s3 = _stage3(b)
    ca = {c["id"]: c for c in a["constraints"]["enforced"]}
    cb = {c["id"]: c for c in b["constraints"]["enforced"]}
    for i in sorted(set(ca) | set(cb), key=str):
        if ca.get(i) != cb.get(i):
            c = ca.get(i) or cb.get(i)
            own = key_reasons.get(f"constraint:{i}")
            if (s3 and i in ca and i in cb and cb[i] == s3["enforced"].get(i)
                    and ca[i].get("binds") == cb[i].get("binds")):
                # (tested first: with the same `binds`, the entry differs by the restatement alone, whatever page
                # differences its keys have)
                w = STAGE3
            else:
                w = own.most_common(1)[0][0] if own else next((why(x) for x in c["cats"] if why(x)), None)
            add("catalogue constraint", i, ca.get(i), cb.get(i), w)
    for f in sorted(set(a) | set(b)):
        if f in ("keys", "tied", "constraints"):
            continue
        if a.get(f) != b.get(f):
            w = STAGE3 if f == "relations" and s3 and a.get(f) is None and b.get(f) == s3["relations"] else None
            add(f"catalogue {f}", None, a.get(f), b.get(f), w)
    rest = lambda c: {k: v for k, v in c["constraints"].items() if k != "enforced"}  # noqa: E731
    if rest(a) != rest(b):
        add("catalogue constraints", None, rest(a), rest(b), STAGE3 if s3 and rest(b) == s3["rest"] else None)
    return out


def key_reasons_of(diffs: list[dict]) -> dict[str, Counter]:
    """key → Counter of the reasons of its page differences (catalogue_diff's `key_reasons`)."""
    out: dict[str, Counter] = defaultdict(Counter)
    for d in diffs:
        if not d["reason"]:
            continue
        if d["aspect"].startswith(("key", "tied", "as_base")) and d["cat"]:
            out[d["cat"]][d["reason"]] += 1
        elif d["aspect"].startswith("constraint"):
            out[f"constraint:{d['cat']}"][d["reason"]] += 1
        elif d["cat"]:
            out[d["cat"]][d["reason"]] += 1
            if d["owner"]:
                out[f"{d['cat']}@{d['owner']}"][d["reason"]] += 1
        elif d["aspect"].startswith("word.") and d["choice"] == "default":
            out[f"@{d['slot']}"][d["reason"]] += 1   # (a place key's `word`: the default text at its slot)
        if d["choice"] not in ("default", "catalogue"):
            for k in json.loads(d["choice"]):
                out[k][d["reason"]] += 1
    return out


# --- the run ----------------------------------------------------------------------------------------------------------

_ENG = None


def _engines():
    global _ENG
    if _ENG is None:
        from mushaf_data.api import Mushaf as Old
        from mushaf_model.api import Mushaf as New
        _ENG = (Old(), New())
    return _ENG


def _job(args) -> tuple:
    rawi, pages, old_root, new_root = args
    m, F = _engines()
    po, pn = load_packs(Path(old_root), rawi), load_packs(Path(new_root), rawi)
    diffs, absent, missing = [], [], []
    for p in pages:
        if p not in po or p not in pn:
            missing.append({"rawi": rawi, "page": p, "old": p in po, "new": p in pn})
            continue
        S = Stage1(m, F, rawi, p, po[p])
        for d in page_diff(S, po[p], pn[p]):
            diffs.append({"rawi": rawi, "page": p, **d})
        for d in predicted_absent(S, po[p], pn[p]):
            absent.append({"rawi": rawi, "page": p, "reason": d[0], "call": d[1], "kind": d[2],
                           "detail": _short(list(d[3:]))})
    return rawi, pages, diffs, absent, missing


def index_diff(old_root: Path, new_root: Path, gone: set = frozenset()) -> list[dict]:
    """The pages each bundle holds; `gone`: (rawi, page) one build lacks (a difference they explain is `missing
    page`, not named)."""
    a = json.loads((old_root / LAYOUT / "index.json").read_text())["bundles"]
    b = json.loads((new_root / LAYOUT / "index.json").read_text())["bundles"]
    pa, pb = {k: v["pages"] for k, v in a.items()}, {k: v["pages"] for k, v in b.items()}
    out = []
    for k in sorted(set(pa) | set(pb)):
        if pa.get(k) != pb.get(k):
            g = frozenset(p for r, p in gone if r == k.split("/")[0])
            how = "missing page" if _strip(pa.get(k), g) == _strip(pb.get(k), g) else "unpredicted"
            out.append({"choice": "index", "aspect": "index", "rawi": "*", "page": None, "slot": None, "owner": None,
                        "cat": k, "old": _short(pa.get(k)), "new": _short(pb.get(k)), "reason": None, "how": how})
    return out


def _ranges(xs) -> str:
    return FP._ranges(sorted(set(xs)))


def run(ruwat: list[str], pages: list[int], old_root: Path, new_root: Path, jobs: int, out_dir: Path) -> int:
    t0 = time.time()
    chunks = [pages[i:i + 40] for i in range(0, len(pages), 40)]
    todo = [(r, c, str(old_root), str(new_root)) for r in ruwat for c in chunks]
    diffs, absent, missing = [], [], []
    if jobs == 1:
        results = map(_job, todo)
    else:
        results = ProcessPoolExecutor(jobs).map(_job, todo)
    for n, (rawi, ps, d, a, mi) in enumerate(results, 1):
        diffs += d
        absent += a
        missing += mi
        print(f"\r{n}/{len(todo)} jobs", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    by_rawi = defaultdict(list)
    for d in diffs:
        by_rawi[d["rawi"]].append(d)
    gone = {(x["rawi"], x["page"]) for x in missing}
    whole = set(pages) >= set(range(1, 605))   # (the catalogue and the index hold every page: compared on a whole run)
    for r in (ruwat if whole else []):
        for d in catalogue_diff(load_catalogue(old_root, r), load_catalogue(new_root, r), key_reasons_of(by_rawi[r]),
                                frozenset(p for x, p in gone if x == r)):
            diffs.append({"rawi": r, "page": None, **d})
    if whole:
        diffs += [d for d in index_diff(old_root, new_root, gone) if d["cat"].split("/")[0] in ruwat]
    errs = {}   # (rawi, page) → the build's error, where a build has no pack for the page
    for side, root in (("old", old_root), ("new", new_root)):
        f = root / "build.json"
        for e in (json.loads(f.read_text())["errors"] if f.exists() else []):
            errs[(e["rawi"], e["page"])] = f"{side} build: {e['error']}"
    for x in missing:
        x["error"] = errs.get((x["rawi"], x["page"]))
    return report(diffs, absent, missing, ruwat, pages, old_root, new_root, out_dir, time.time() - t0)


def report(diffs, absent, missing, ruwat, pages, old_root, new_root, out_dir: Path, secs: float) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pages").mkdir(exist_ok=True)
    bad = [d for d in diffs if not d["reason"]]
    lines = []
    p = lines.append
    p(f"Packs: {old_root.relative_to(ROOT) if old_root.is_relative_to(ROOT) else old_root} (old engine) against "
      f"{new_root.relative_to(ROOT) if new_root.is_relative_to(ROOT) else new_root} (the model); ruwāt {len(ruwat)}, "
      f"pages {_ranges(pages)}")
    p(f"  {len(diffs)} differences: {len(diffs) - len(bad)} under a reason, {len(bad)} not "
      f"({Counter(d['how'].split(' (')[0] for d in bad).most_common()}); pages missing from a build: {len(missing)}")
    hows = Counter(d["how"].split(" (")[0] for d in diffs if d["reason"])
    p("  named how: " + ", ".join(f"{k} {v}" for k, v in hows.most_common()))
    p("  by aspect: " + ", ".join(f"{k} {v}" for k, v in Counter(d["aspect"] for d in diffs).most_common()))
    per = defaultdict(lambda: {"n": 0, "default": 0, "choice": 0, "catalogue": 0, "ruwat": Counter(), "pages": set(),
                               "aspects": Counter()})
    for d in diffs:
        if not d["reason"]:
            continue
        e = per[d["reason"]]
        e["n"] += 1
        e["default" if d["choice"] == "default" else "catalogue" if d["choice"] == "catalogue" else "choice"] += 1
        e["ruwat"][d["rawi"]] += 1
        if d["page"]:
            e["pages"].add(d["page"])
        e["aspects"][d["aspect"]] += 1
    pred = Counter(a["reason"] for a in absent)
    p(f"\n  under a reason ({sum(e['n'] for e in per.values())}); per reason: count (default view / under a choice / "
      "catalogue), aspects, ruwāt, pages:")
    for why, e in sorted(per.items(), key=lambda kv: -kv[1]["n"]):
        p(f"    {e['n']:7}  {why} ({e['default']} / {e['choice']} / {e['catalogue']}): {(STAGE3_TEXT if why == STAGE3 else MP.record_reason_text(why))[:150]}")
        p("             aspects: " + ", ".join(f"{k} {v}" for k, v in e["aspects"].most_common()))
        p("             ruwāt: " + ", ".join(f"{r} {e['ruwat'][r]}" for r in ruwat if e["ruwat"][r]))
        p(f"             pages ({len(e['pages'])}): {_ranges(e['pages'])[:600]}")
    p(f"\n  the other direction: stage 1's default differences on the pages the packs would show (VISIBLE) and no pack "
      f"difference took: {len(absent)}")
    for why, n in pred.most_common():
        ex = [a for a in absent if a["reason"] == why]
        p(f"    {n:7}  {why}: kinds {dict(Counter(a['kind'] for a in ex).most_common())}; e.g. "
          f"{ex[0]['rawi']} p{ex[0]['page']} {ex[0]['call']} {ex[0]['detail'][:160]}")
    if missing:
        p(f"\n  PAGES MISSING FROM A BUILD ({len(missing)}):")
        for x in missing:
            p(f"    {x['rawi']} p{x['page']}: in old {x['old']}, in model {x['new']}; {x.get('error')}")
    if bad:
        p(f"\n  NOT NAMED ({len(bad)}):")
        for d in bad[:80]:
            p(f"    {d['rawi']} p{d['page']} {d['choice'][:80]} {d['aspect']} {d['slot']} {d['owner']} {d['cat']}: "
              f"{d['how']}; {d['old'][:100]} → {d['new'][:100]}")
    p(f"\n  {len(bad)} not named ({secs:.0f} s)")
    text = "\n".join(lines) + "\n"
    (out_dir / "summary.txt").write_text(text, encoding="utf-8")
    by_page = defaultdict(list)
    for d in diffs:
        by_page[d["page"]].append(d)
    for a in absent:
        by_page[a["page"]].append({**a, "aspect": "predicted, not in the packs"})
    for pg, ds in by_page.items():
        name = f"p{pg:03}.txt" if pg else "catalogue.txt"
        rows = []
        for r in ruwat + ["*"]:
            xs = [d for d in ds if d["rawi"] == r]
            if not xs:
                continue
            rows.append(f"== {r}")
            for d in xs:
                if d["aspect"] == "predicted, not in the packs":
                    rows.append(f"  [stage 1 only] {d['reason']}: {d['call']} {d['kind']} {d['detail']}")
                    continue
                rows.append(f"  {d['reason'] or 'NOT NAMED: ' + d['how']} | {d['choice']} | {d['aspect']} "
                            f"{d['slot'] or ''} {d['owner'] if d['owner'] != d['slot'] else ''} {d['cat'] or ''}")
                rows.append(f"      old {d['old']}")
                rows.append(f"      new {d['new']}")
        (out_dir / "pages" / name).write_text("\n".join(rows) + "\n", encoding="utf-8")
    (out_dir / "diff.json").write_text(json.dumps({"diffs": diffs, "absent": absent, "missing": missing},
                                                  ensure_ascii=False) + "\n", encoding="utf-8")
    print(text)
    return len(bad) + len(missing)


def main(argv=None) -> int:
    from mushaf_model.sources import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--old", type=Path, default=OLD)
    ap.add_argument("--new", type=Path, default=NEW)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--rawi", default=",".join(RUWAT))
    ap.add_argument("--pages", default="1-604")
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args(argv)
    return 1 if run(a.rawi.split(","), MP._range(a.pages), a.old.resolve(), a.new.resolve(), a.jobs,
                    a.out.resolve()) else 0


if __name__ == "__main__":
    sys.exit(main())
