"""The base words' tags that come from a place list or a table (docs/usul-model.md §8 step 3; base.TAGS, kind b): written
once by the statements build (mushaf_model/statements_build.py) as data/statements/tags.yaml, tag → spine slots, and
read here by base.py instead of the old engine's place functions.

    places(tag)    the slots of a tag, from data/statements/tags.yaml
    lexicon(name)  a word list of the old engine's code, from data/statements/lexicon.yaml (patterns.py reads it)

Both files are written by the statements build (statements_build.tag_places, statements_build.lexicon: the build's only
use of the old engine's place functions and lists); this module imports nothing of the old engine.

The tags (each the place function it is generated from, and the table behind it):

  silah_listed        usul_tables._silah_listed_places    data/usul/silah_ha.yaml listed (the hāʾ between two mutaḥarriks)
  ya_idafa            usul_tables._ya_places              data/usul/ya_idafa.yaml listed
  badal_listed        usul_tables._badal_listed_places    data/usul/badal.yaml listed (الآن، آلآن)
  hamz_mufrad_listed  usul_tables._hamz_mufrad_places     data/usul/hamz_mufrad.yaml listed
  hamzatayn_listed    usul_tables._hamzatayn_listed_places data/usul/hamzatayn.yaml listed
  naql_listed         usul_tables._naql_listed_places     data/usul/naql.yaml listed
  hadhf_listed        usul_tables._hadhf_damm_places      data/usul/hadhf_damm.yaml listed
  kabir_listed        usul._mutaq_places                  data/usul/idgham_kabir.yaml listed (al-Sūsī's idghām)
  saghir_listed       usul_tables._saghir_word_places     data/usul/idgham_saghir.yaml listed (inside one word)
  ha_dropped          usul_tables._ha_dropped_places      data/usul/ha_mim_jam.yaml listed (Ruways' fifteen)
  ya_zaida            usul_tables._ya_zaida_places        data/usul/ya_zaida.yaml listed
  imala_listed        usul_tables._imala_listed_places    data/usul/imala.yaml listed
  verb_yahya          cases.VERB_YAHYA                    a place list in the old engine's code (the verb يحيى)
  ras_ay:<count>      cases.ras_ay                        data/counts.yaml (an āyah's last word in the eleven sūrahs)

A slot list is the place function's result as it is (its filters included); the test that the generated files are
current (tests/test_model_statements.py) is what keeps this file and the functions the same.

The word lists (lexicon.yaml; docs/history-usul-model.md, "Before the swap, part 2"), each copied from the old engine as it is:

  root_ha          usul.ROOT_HA              a hāʾ of the root, not the pronoun (wafi 68): a pattern of words
  ha_yaa           usul.HA_YAA               عليهم، إليهم، لديهم (wafi 51): a pattern of words
  faala            cases.FAALA               the fuʿlā / faʿlā / fiʿlā words (wafi 150)
  never_mumal      occurrences.NEVER_MUMAL_PLAIN  the five words never tilted, by their letters (wafi 142-143)
  fawatih_letters  usul.FAWATIH_LETTERS      the openings' letters whose name's alif is tilted (wafi 284-285; idah 141, 144)
  word_imala       usul.WORD_IMALA           the word-list imālah categories and their patterns (wafi 150-151, 153-154, 230)
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS_FILE = ROOT / "data" / "statements" / "tags.yaml"
LEXICON_FILE = ROOT / "data" / "statements" / "lexicon.yaml"

PLACE_TAGS = ("silah_listed", "ya_idafa", "badal_listed", "hamz_mufrad_listed", "hamzatayn_listed", "naql_listed",
              "hadhf_listed", "kabir_listed", "saghir_listed", "ha_dropped", "ya_zaida", "imala_listed", "verb_yahya")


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
    """One word list of data/statements/lexicon.yaml (its `from`, `cite` and its words or pattern); KeyError if absent."""
    return _lexicon()[name]
