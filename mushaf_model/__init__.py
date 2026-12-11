"""The lower half's engine, the uṣūl model (docs/usul-model.md): the default since 2026-12-10. The old engine,
mushaf_data/, is frozen and selectable with MUSHAF_ENGINE=old; it stays the oracle the model is checked against.

Segments (§5.1), the decoder and the ḍabṭ writer (§5.6); base words and the rules (§5.1, §5.3: rules.py, and the
strata in shape.py, hamz.py, idgham.py, imala.py, and the waqf of Ḥamzah in waqf.py, §6); farsh variants as segments (§5.2, variants.py) and boundary sign sets (§5.7,
signs.py)."""
from . import rules  # noqa: F401  (first: the strata's modules import rules.py, which lists their rules at its end)
