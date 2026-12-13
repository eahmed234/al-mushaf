"""The base words' tags that come from a place list or a table (docs/usul-model.md; base.TAGS, kind b): kept in
data/statements/tags.yaml, tag → spine slots, and read here by base.py.

    places(tag)    the slots of a tag, from data/statements/tags.yaml
    lexicon(name)  a word list, from data/statements/lexicon.yaml (patterns.py reads it)

The tags (each with the table behind it):

  silah_listed        silah_ha.yaml listed (the hāʾ between two mutaḥarriks)
  ya_idafa            ya_idafa.yaml listed
  badal_listed        badal.yaml listed (الآن، آلآن)
  hamz_mufrad_listed  hamz_mufrad.yaml listed
  hamzatayn_listed    hamzatayn.yaml listed
  naql_listed         naql.yaml listed
  hadhf_listed        hadhf_damm.yaml listed
  kabir_listed        idgham_kabir.yaml listed (al-Sūsī's idghām)
  saghir_listed       idgham_saghir.yaml listed (inside one word)
  saghir_pair         idgham_saghir.yaml listed (a named pair across two words: both words)
  ha_dropped          ha_mim_jam.yaml listed (Ruways' fifteen)
  ya_zaida            ya_zaida.yaml listed
  imala_listed        imala.yaml listed
  verb_yahya          the verb يحيى
  ras_ay:<count>      data/counts.yaml (an āyah's last word in the eleven sūrahs)

The word lists (lexicon.yaml):

  root_ha          a hāʾ of the root, not the pronoun (wafi 68): a pattern of words
  ha_yaa           عليهم، إليهم، لديهم (wafi 51): a pattern of words
  faala            the fuʿlā / faʿlā / fiʿlā words (wafi 150)
  never_mumal      the five words never tilted, by their letters (wafi 142-143)
  fawatih_letters  the openings' letters whose name's alif is tilted (wafi 284-285; idah 141, 144)
  word_imala       the word-list imālah categories and their patterns (wafi 150-151, 153-154, 230)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS_FILE = ROOT / "data" / "statements" / "tags.yaml"
LEXICON_FILE = ROOT / "data" / "statements" / "lexicon.yaml"

PLACE_TAGS = ("silah_listed", "ya_idafa", "badal_listed", "hamz_mufrad_listed", "hamzatayn_listed", "naql_listed",
              "hadhf_listed", "kabir_listed", "saghir_listed", "saghir_pair",
              "ha_dropped", "ya_zaida", "imala_listed", "verb_yahya")


@lru_cache(maxsize=1)
def _all() -> dict[str, frozenset]:
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    doc = yaml.load(TAGS_FILE.read_text(encoding="utf-8"), Loader=loader) or {}
    return {t: frozenset(v or ()) for t, v in doc.items()}


def places(tag: str) -> frozenset:
    """The slots that carry `tag` (data/statements/tags.yaml); KeyError for a tag the file does not have."""
    return _all()[tag]


def ras_ay_tags() -> list[str]:
    return [t for t in _all() if t.startswith("ras_ay:")]


@lru_cache(maxsize=1)
def _lexicon() -> dict:
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(LEXICON_FILE.read_text(encoding="utf-8"), Loader=loader) or {}


def lexicon(name: str) -> dict:
    """One word list of data/statements/lexicon.yaml (its `cite` and its words or pattern); KeyError if absent."""
    return _lexicon()[name]
