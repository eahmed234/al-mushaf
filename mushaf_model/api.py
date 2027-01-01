"""The engine for Python: `Mushaf` asks the Rust library (engine/) and gives its answers as Python values.

    m = Mushaf()
    m.read("warsh", "2:5")                            # [Word]: the text, the farsh, the rules and what each may be
    m.read("warsh", "2:5", {"badal": "tul"})          # under a choice; ValueError where it may not be read
    m.choices("warsh", "2:5")                         # {key: {value: pages}}: what the passage lets a reader choose

A reference is a sūrah, an āyah or a run of them ("18", "2:255", "2:1-2:5"). `stop`: whether the passage ends in a stop; by
default it does where it ends an āyah. The library is built when it is missing or older than its source.
"""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path

from mushaf_core.paths import ROOT, SPINE

__all__ = ["Mushaf", "Word", "Rule", "Ways", "EngineError", "FARSH_FEATURE", "hafs_text", "span"]

FARSH_FEATURE = "farsh_feature"   # `Rule.cat` of a farsh text's feature

ENGINE = ROOT / "engine"
NAME = {"darwin": "libmushaf_engine.dylib", "win32": "mushaf_engine.dll"}.get(sys.platform, "libmushaf_engine.so")
LIBRARY = ENGINE / "target" / "release" / NAME


class EngineError(RuntimeError):
    """The engine could not be built or loaded."""


@dataclass
class Rule:
    cat: str                    # the key read, or "farsh_feature"
    table: str
    case: str
    wujuh: dict[str, list[str]]   # what the passage offers: value → pages
    chosen: str
    text_visible: bool          # False: the text cannot show it
    at: list[dict] = field(default_factory=list)   # [{slot, clusters}]: the letters it changed
    feature: dict | None = None   # of a farsh text: {name, at, of, into}


@dataclass
class Word:
    slot: str
    hafs: str
    text: str | None            # None: a farsh word with no written text
    farsh: list[dict] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    stop: bool = False
    waqf: str | None = None     # the stop form's label
    tahrir: list = field(default_factory=list)
    source: str = "hafs"
    wanted: str | None = None


@dataclass
class Ways:
    """How the last letter of a stop is read."""
    ways: list                  # [(end, length or None)], the default first
    more: list                  # those of the second madhhab alone
    why: str | None
    cites: list[str]


def _word(w: dict) -> Word:
    return Word(**{**w, "rules": [Rule(**r) for r in w["rules"]]})


def _source_time() -> float:
    files = [ENGINE / "Cargo.toml", ENGINE / "Cargo.lock", *(ENGINE / "src").rglob("*.rs")]
    return max(f.stat().st_mtime for f in files)


def build() -> Path:
    """The library, built again where its source is newer."""
    if not LIBRARY.exists() or LIBRARY.stat().st_mtime < _source_time():
        try:
            subprocess.run(["cargo", "build", "--release", "--lib"], cwd=ENGINE, check=True)
        except (OSError, subprocess.CalledProcessError) as e:
            raise EngineError(f"the engine was not built ({e}): it needs Rust, https://rustup.rs") from e
        LIBRARY.touch()   # (cargo leaves the time alone where only comments changed)
    return LIBRARY


@lru_cache(maxsize=1)
def _library() -> ctypes.CDLL:
    lib = ctypes.CDLL(str(build()))
    lib.mushaf_ask.argtypes, lib.mushaf_ask.restype = [ctypes.c_char_p, ctypes.c_size_t], ctypes.c_void_p
    lib.mushaf_free.argtypes = [ctypes.c_void_p]
    return lib


class Mushaf:
    """The readings of the twenty ruwāt, from the data under `root`."""

    def __init__(self, root: Path = ROOT, spine: Path = SPINE):
        self.root, self.spine = str(root), str(spine)

    def ask(self, call: str, **question):
        """The engine's answer (engine/src/ffi.rs lists the calls); ValueError where the question has none."""
        q = json.dumps({"root": self.root, "spine": self.spine, "call": call, **question}, ensure_ascii=False).encode()
        lib = _library()
        p = lib.mushaf_ask(q, len(q))
        try:
            a = json.loads(ctypes.string_at(p))
        finally:
            lib.mushaf_free(p)
        if "error" in a:
            raise ValueError(a["error"])
        return a["ok"]

    def read(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None, marks: bool = False) -> list[Word]:
        """The words of the passage. `marks`: each rule also says which letters it changed."""
        ws = self.ask("read", rawi=rawi, ref=ref, choice=choice, stop=stop, marks=marks)
        return [_word(w) for w in ws]

    def choices(self, rawi: str, ref: str, stop: bool | None = None) -> dict[str, dict[str, list[str]]]:
        """What the passage lets a reader choose: key → value → pages, the default value first."""
        return self.ask("choices", rawi=rawi, ref=ref, stop=stop)

    def span(self, rawi: str, ref: str) -> list[str]:
        """The slots of the passage, in the rāwī's reading."""
        return self.ask("span", rawi=rawi, ref=ref)

    def switches(self, rawi: str, ref: str, stop: bool | None = None) -> Callable[[dict], dict[str, str | None]]:
        """A function: a choice → the words it changes, slot → text (ValueError where it may not be read)."""
        def switch(choice: dict) -> dict[str, str | None]:
            got, = self.ask("switches", rawi=rawi, ref=ref, choices=[choice], stop=stop)
            if "error" in got:
                raise ValueError(got["error"])
            return got["ok"]
        return switch

    def candidates(self, rawi: str, ref: str, stop: bool | None = None) -> dict[str, set[str]]:
        """slot → every text the rāwī's reading gives the word, in the order of the passage: the default's, and what one switch
        makes of it. A switch the relations refuse alone is tried with one of another key too, and so are two whose rules meet
        on a word (`switches` in engine/src/record.rs, whose texts the record holds)."""
        return {s: set(t) for s, t in self.ask("candidates", rawi=rawi, ref=ref, stop=stop).items()}

    def farsh_texts(self, rawi: str, slot: str) -> dict[str, list[str]]:
        """The rāwī's farsh readings of a word, the default first: the `farsh:<slot>` value → the readings it writes."""
        return self.ask("farsh_texts", rawi=rawi, slot=slot)

    def unreadable(self, text: str) -> str | None:
        """Why the engine cannot read a farsh text; None where it can."""
        return self.ask("unreadable", text=text)

    def stop_word(self, rawi: str, ref: str, stop: bool | None = None) -> str | None:
        """The word of the stop before its stop form, where the rāwī has one."""
        return self.ask("stop_word", rawi=rawi, ref=ref, stop=stop)

    def stop_ways(self, rawi: str, ref: str, choice: dict | None = None) -> Ways | None:
        """How the last letter is read where the passage stops: sukūn, ishmām, rawm, and the length before it."""
        w = self.ask("stop_ways", rawi=rawi, ref=ref, choice=choice)
        return w and Ways(**w)

    def stop_results(self, rawi: str, ref: str) -> dict | None:
        """Every distinct result of a stop on the passage's last word that changes its hamzah: {results: [{text, labels}],
        count}, a result the forms have no name for with no labels, `count` with the ways of the stop itself."""
        return self.ask("stop_results", rawi=rawi, ref=ref)

    def starts(self, rawi: str, slot: str) -> list[dict]:
        """How the rāwī starts on a word, the default first: [{label, cites, text, word, choice}], `word` its `Word`; `choice`
        makes a passage that begins there begin so."""
        return [{**x, "word": _word(x["word"])} for x in self.ask("starts", rawi=rawi, slot=slot)]

    def resumes(self, rawi: str, slot: str, waqf: str | None = None) -> dict | None:
        """Where the rāwī starts again after a stop on the word, where that is not the next word."""
        return self.ask("resumes", rawi=rawi, slot=slot, waqf=waqf)

    def between(self, rawi: str, sura: int, nxt: int | None = None) -> dict[str, list[str]]:
        """The ways from the end of a sūrah to the start of the next, or of `nxt`: way → pages."""
        return self.ask("between", rawi=rawi, sura=sura, next=nxt)

    def basmalah(self, rawi: str, slot: str) -> dict[str, list[str]]:
        """Whether a reading that starts at the word opens with the basmalah."""
        return self.ask("basmalah", rawi=rawi, slot=slot)

    def letters(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None, rawm: bool = False) -> list[dict]:
        """Every rāʾ and lām as it is read: [{slot, letter, values, cite, own}], the value read first; `own`: a reader's own
        statement and not the rule of all. `rawm`: the stop is made with rawm where its vowel has it."""
        return self.ask("letters", rawi=rawi, ref=ref, choice=choice, stop=stop, rawm=rawm)

    def sites(self, rawi: str, ref: str, stop: bool | None = None) -> list[tuple[str, str]]:
        """The words at which a rule asks what the reader may choose: (slot, the choice's key)."""
        return [tuple(x) for x in self.ask("sites", rawi=rawi, ref=ref, stop=stop)]

    def numbering(self, rawi: str) -> dict:
        """The rāwī's āyah numbering, as the pages are drawn with it: {name, ends}, the count and slot → the number of the verse
        that ends after the word, in the order of the muṣḥaf."""
        return self.ask("numbering", rawi=rawi)

    @cached_property
    def places(self) -> list[dict]:
        """The words where a rāwī has other values than elsewhere (data/statements/place_wujuh.yaml)."""
        return self.ask("places")


@lru_cache(maxsize=1)
def _default() -> Mushaf:
    return Mushaf()


def span(rawi: str, ref: str) -> list[str]:
    """The slots of the passage in the rāwī's reading."""
    return _default().span(rawi, ref)


def hafs_text(slot: str) -> str:
    """Ḥafṣ's word at the slot, or an added word's own text."""
    return _default().ask("hafs_text", slot=slot)


def madd(of: str, **question):
    """A question about the places of the madd signs, or the madd data (`Question` in engine/src/madd_data.rs)."""
    return _default().ask("madd", madd={"of": of, **question})


def shown(of: str, **question):
    """A question about what a build shows a reader a verse for (`Question` in engine/src/shown.rs)."""
    return _default().ask("shown", shown={"of": of, **question})
