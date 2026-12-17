"""The statements layer's resolver (docs/usul-model.md §5.4): which values a rāwī has for a rule's key at a site, from
data/statements/ alone (edited by hand).

    S = load()                                   # data/statements, once per process
    a = S.resolve(rawi, key, slot)               # Answer: values (first = default), the choice key, the statement
    S.values(rawi, key, slot)                    # a.values
    p = Params(rawi, slots, choice)              # the rules' parameters (rules.run's `params(key, word index)`)

A statement: `id` (the choice key; "{key}" and "{place}" stand for the key asked and the slot), `rule` (a key a rule
asks, or `table:<name>`: every key whose `listed` table it is, keys.yaml), `where` (a selector: {} every
site, {place: [slots]}, {lemma: [words]} (lemmas.yaml gives each word's slots), {tag: [tags]} the site's word carries
one), `when` (optional: {edition: kubra} or {option: <table>:<id>}), `values` (rāwī → values in order, first the
default; `default` for a rāwī the statement does not name), `cite` (a list, or rāwī → list), and optionally `source`
(pages not shown in the packs), `unread` (rāwī → values the table states that no key takes: kept, not read), `case`
and `words` (a listed statement: the case it is listed under, its words). Two kinds act on the
key rather than its values: `refile` (`as`: at these places a key of the table that is not among `as` is read as the
first of them, the table's own case of the place) and `own_key` (the place's choice is its own whatever the values).

Most specific wins: a place beats a lemma, a lemma beats a tag, a tag beats the empty selector; at the same selector
rank a statement whose rule is the key beats one whose rule is the key's table, and one whose `when` holds beats one
without. A statement counts for a rāwī only if it names him with a value the key takes (keys.yaml `values`). Two
statements of the same rank naming the rāwī on one site raise `Conflict`. No statement naming him: the `default` of the
key's empty-selector statement.

The choice key: the winning statement's id, "{key}@{place}" read as `<key>@<slot>` only where its values differ, as a
set, from what the rāwī reads there without the statements of its rank and above, or where it is `own_key`; else the key.
mushaf_model/validate.py checks the files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "statements"
META = ("keys.yaml", "lemmas.yaml", "tags.yaml", "lexicon.yaml", "cases.yaml", "kabir_letters.yaml",
        "saghir_letters.yaml", "zaid_letters.yaml")   # no statements
RANK = {"place": 3, "lemma": 2, "tag": 1}


class Conflict(ValueError):
    """Two statements of equal rank name the rāwī on one site."""


class NoValue(ValueError):
    """No statement gives the key a value (no statement names the rāwī and none has a default)."""


@dataclass
class Answer:
    values: list[str]
    key: str                     # the choice key
    base: str                    # the key read (the asked key, or the table's own case at a refiled place)
    statement: dict | None = field(default=None, repr=False)


def _name(s: dict) -> str:
    """A statement as a message names it: its rule and kind, and its first place or lemma."""
    w = s.get("where") or {}
    at = (w.get("place") or w.get("lemma") or w.get("tag") or [""])[0]
    return f"{s.get('rule')} {s.get('kind')}{' ' + str(at) if at else ''}"


def _load_yaml(path: Path):
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(path.read_text(encoding="utf-8"), Loader=loader)


class Statements:
    def __init__(self, statements: list[dict], keys: dict, lemmas: dict | None = None):
        self.statements, self.keys = statements, keys
        self.lemma_slots = {w: frozenset(v) for w, v in (lemmas or {}).items()}
        self.by_rule_any: dict[str, list] = {}      # rule → statements with an empty or tag selector
        self.by_place: dict[tuple, list] = {}       # (rule, slot) → place statements
        self.by_lemma: dict[tuple, list] = {}       # (rule, slot) → lemma statements
        self.refile: dict[tuple, dict] = {}         # (rule, slot) → refile statement
        for s in statements:
            w = s.get("where") or {}
            if s.get("kind") == "refile":
                for p in w.get("place") or []:
                    self.refile[s["rule"], p] = s
                continue
            if "place" in w:
                for p in w["place"]:
                    self.by_place.setdefault((s["rule"], p), []).append(s)
            elif "lemma" in w:
                for lem in w["lemma"]:
                    for p in self.lemma_slots.get(lem, ()):
                        self.by_lemma.setdefault((s["rule"], p), []).append(s)
            else:
                self.by_rule_any.setdefault(s["rule"], []).append(s)
        self._cache: dict = {}

    # --- what applies --------------------------------------------------------------------------------------------
    def _rules(self, key: str) -> tuple[str, ...]:
        k = self.keys.get(key) or {}
        return (key, "table:" + k["listed"]) if k.get("listed") else (key,)

    def _vals(self, s: dict, rawi: str, key: str) -> list[str]:
        voc = (self.keys.get(key) or {}).get("values")
        vs = (s.get("values") or {}).get(rawi) or []
        return [v for v in vs if voc is None or v in voc]

    @staticmethod
    def _gate(s: dict, edition: str, options: tuple) -> int | None:
        """1 if the statement's `when` holds, 0 if it has none, None if it does not hold."""
        w = s.get("when")
        if not w:
            return 0
        if "edition" in w:
            return 1 if w["edition"] == edition else None
        if "option" in w:
            return 1 if w["option"] in options else None
        return None

    def _candidates(self, key: str, slot: str, tags, edition: str, options: tuple):
        """(rank tuple, statement) for every statement whose selector and gate hold at the site."""
        out = []
        for rule in self._rules(key):
            spec = 1 if rule == key else 0
            for s in self.by_place.get((rule, slot), ()):
                g = self._gate(s, edition, options)
                if g is not None:
                    out.append(((RANK["place"], spec, g), s))
            for s in self.by_lemma.get((rule, slot), ()):
                g = self._gate(s, edition, options)
                if g is not None:
                    out.append(((RANK["lemma"], spec, g), s))
            for s in self.by_rule_any.get(rule, ()):
                g = self._gate(s, edition, options)
                if g is None:
                    continue
                w = s.get("where") or {}
                if "tag" in w:
                    if tags and set(w["tag"]) & set(tags):
                        out.append(((RANK["tag"], spec, g), s))
                else:
                    out.append(((0, spec, g), s))
        return out

    def _best(self, rawi, key, cands, below=None):
        """The winning (rank, statement, values) among `cands` for the rāwī (only ranks < `below` if given)."""
        named = [(r, s, v) for r, s in cands if (below is None or r < below) and (v := self._vals(s, rawi, key))]
        if not named:
            return None
        top = max(r for r, _, _ in named)
        win = [x for x in named if x[0] == top]
        if len(win) > 1:
            raise Conflict(f"{rawi} {key}: {len(win)} statements of rank {top} ({', '.join(_name(x[1]) for x in win)})")
        return win[0]

    def _default(self, rawi, key, cands, below=None):
        for r, s, in sorted(cands, key=lambda x: x[0], reverse=True):
            if (below is None or r < below) and not (s.get("where") or {}) and "default" in (s.get("values") or {}):
                return list(s["values"]["default"]), s
        raise NoValue(f"{rawi} {key}: no statement names the rāwī and none has a default")

    # --- the answer ----------------------------------------------------------------------------------------------
    def resolve(self, rawi: str, key: str, slot: str, tags=frozenset(), edition: str = "sughra",
                options: tuple = ()) -> Answer:
        ck = (rawi, key, slot, frozenset(tags) if tags else None, edition, tuple(options))
        if ck in self._cache:
            return self._cache[ck]
        base = self._read_as(key, slot)
        a = self._answer(rawi, base, slot, self._candidates(base, slot, tags, edition, options))
        self._cache[ck] = a
        return a

    def _read_as(self, key: str, slot: str) -> str:
        """The key read at the slot: the asked key, or the table's own case at a refiled place."""
        rf = next((self.refile[r, slot] for r in self._rules(key) if (r, slot) in self.refile), None)
        if rf is not None and key not in rf["as"]:
            return rf["as"][0]
        return key

    def _answer(self, rawi: str, base: str, slot: str, cands) -> Answer:
        """resolve's answer from the candidates of the key read (`base`) at the slot. Whether it raises (Conflict,
        NoValue) depends on the rāwī, `base` and `cands` alone; the slot only names the choice key."""
        win = self._best(rawi, base, cands)
        if win is None:
            vals, st = self._default(rawi, base, cands)
            a = Answer(vals, base, base, st)
        else:
            rank, st, vals = win
            choice = base
            if "{place}" in str(st.get("id", "")) and rank[0] > 0:
                if st.get("own_key") and len(vals) > 1:
                    choice = f"{base}@{slot}"
                else:
                    low = self._best(rawi, base, cands, below=(rank[0], -1, -1))
                    other = low[2] if low else self._default(rawi, base, cands, below=(rank[0], -1, -1))[0]
                    if set(vals) != set(other):
                        choice = f"{base}@{slot}"
            a = Answer(list(vals), choice, base, st)
        return a

    def values(self, rawi: str, key: str, slot: str, **kw) -> list[str]:
        return self.resolve(rawi, key, slot, **kw).values

    def sites(self):
        """Every (key, slot) a statement with a place or lemma selector names (for the build's conflict check)."""
        out = set()
        for (rule, p) in list(self.by_place) + list(self.by_lemma) + list(self.refile):
            for k in self.keys:
                if rule in self._rules(k):
                    out.add((k, p))
        return out


def read_dir(path: Path = DIR) -> tuple[list[dict], dict, dict]:
    sts = []
    for f in sorted(path.glob("*.yaml")):
        if f.name not in META:
            sts += _load_yaml(f) or []
    return sts, _load_yaml(path / "keys.yaml") or {}, _load_yaml(path / "lemmas.yaml") or {}


@lru_cache(maxsize=1)
def load() -> Statements:
    return Statements(*read_dir())


@lru_cache(maxsize=None)
def meta(name: str):
    """data/statements/<name>.yaml, a file of META, as it is (shared: callers must not change it)."""
    return _load_yaml(DIR / f"{name}.yaml") or {}


def conflicts(S: Statements, ruwat) -> list[str]:
    """Every site a selector names where two statements of equal rank name one rāwī, and every key whose rāwī has no
    value."""
    out = []
    # S.resolve(r, k, p, edition=ed) for every site, rāwī and edition, the same messages in the same order, without
    # its per-call work: a site's candidates (no tags, no options) do not depend on the rāwī, so they are found once
    # per site and edition; and whether resolve raises, and its message, depend on the rāwī, the key read and the
    # candidates alone (Statements._answer), so each such triple is judged once (most places share their statements).
    seen: dict = {}   # (rāwī, key read, (rank, statement) of each candidate) → the error message, or None
    for k, p in sorted(S.sites()):
        per_ed = []
        for ed in ("sughra", "kubra"):
            base = S._read_as(k, p)
            cands = S._candidates(base, p, frozenset(), ed, ())
            per_ed.append((base, cands, (base, tuple((rank, id(s)) for rank, s in cands))))
        for r in ruwat:
            for base, cands, sig in per_ed:
                if (r, sig) not in seen:
                    try:
                        S._answer(r, base, p, cands)
                        seen[r, sig] = None
                    except (Conflict, NoValue) as e:
                        seen[r, sig] = str(e)
                if seen[r, sig] is not None:
                    out.append(f"{p} {seen[r, sig]}")
    for k in S.keys:
        for r in ruwat:
            try:
                S.resolve(r, k, "")
            except (Conflict, NoValue) as e:
                out.append(f"(every site) {e}")
    return out


class Params:
    """The rules' parameters from the statements.

    p = Params(rawi, slots, choice, waqf=..., words=..., edition=..., options=...)
    p(key, i)     the value at word i: the reader's choice where it names one of the statement's values (`<key>@<slot>`,
                  then `<key>`, the key read at the site), else the first value
    p.asked       [(slot, key, value, where from)]

    `choice` is the reader's selection (choice key → value). Which selections are valid is the relation layer's (§5.5,
    step 4). `waqf` (slot → stop-form label) and the `waqf`
    key are the stop form the reader chose (mushaf_model/waqf.py), not a statement. `words` (the passage's words) give
    a tag selector its site's tags."""

    def __init__(self, rawi: str, slots: list[str], choice: dict | None = None, waqf: dict | None = None,
                 words=None, edition: str = "sughra", options=(), statements: Statements | None = None):
        self.rawi, self.slots = rawi, slots
        self.choice = dict(choice or {})
        self.waqf = dict(waqf or {})
        self.words = words
        self.edition, self.options = edition, tuple(options)
        self.S = statements or load()
        self.asked: list[tuple[str, str, str, str]] = []

    def _tags(self, i: int):
        if self.words is None or i >= len(self.words):
            return frozenset()
        return frozenset().union(*(s.tags for s in self.words[i])) if self.words[i] else frozenset()

    def answer(self, key: str, i: int) -> Answer:
        return self.S.resolve(self.rawi, key, self.slots[i], tags=self._tags(i), edition=self.edition,
                              options=self.options)

    def __call__(self, key: str, i: int) -> str:
        slot = self.slots[i]
        if key == "waqf":
            v, src = self.waqf_value(slot)
        else:
            v, src = self.value(self.answer(key, i), slot)
        self.asked.append((slot, key, v, src))
        return v

    def value(self, a: Answer, slot: str) -> tuple[str, str]:
        """(value, where from) of a site whose statements' answer is `a`: the choice of `<key>@<slot>`, then of `<key>`,
        where it is one of the answer's values; else the first value. The only place a choice reaches a rule."""
        for k in (f"{a.base}@{slot}", a.base):
            if self.choice.get(k) in a.values:
                return self.choice[k], "choice"
        return a.values[0], "statement"

    def waqf_value(self, slot: str) -> tuple[str, str]:
        """(value, where from) of the `waqf` key at the slot: the stop form chosen there, else the choice's."""
        if slot in self.waqf:
            return self.waqf[slot], "the stop form chosen"
        return self.choice.get("waqf", ""), "choice" if "waqf" in self.choice else "the first result"


def count_of(rawi: str) -> str:
    """The verse count the rāwī's reading follows (the `count` statement's first value: Passage.count)."""
    return load().values(rawi, "count", "")[0]
