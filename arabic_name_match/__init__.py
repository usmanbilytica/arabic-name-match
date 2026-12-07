"""Match person names across Arabic and English spellings."""

__version__ = "0.1.0"

from .core import THRESHOLD, Match, compare, is_match, normalize_arabic, skeleton, tokenize  # noqa: E402

__all__ = ["compare", "is_match", "Match", "tokenize", "normalize_arabic", "skeleton", "THRESHOLD", "__version__"]
