"""Match person names written in Arabic, in English, or in both."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .lexicon import FAMILY_NAMES, GIVEN_NAMES

# --- Arabic normalisation ---------------------------------------------------

_DIACRITICS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭ]")
_ARABIC_FOLD = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي", "ء": None, "ـ": None,
    "ک": "ك", "ی": "ي", "ھ": "ه",
})
_ARABIC_LETTERS = re.compile(r"[ء-يٮ-ۓ]+")
_HAS_ARABIC = re.compile(r"[؀-ۿ]")


def normalize_arabic(text: str) -> str:
    """Remove diacritics and tatweel, and fold letter forms that are spelt inconsistently."""
    text = _DIACRITICS.sub("", text)
    return text.translate(_ARABIC_FOLD)


def normalize_latin(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("'", "").replace("`", "").replace("’", "")
    return re.sub(r"[^a-z]+", " ", text).strip()


# --- Name structure ---------------------------------------------------------

AR_CONNECTORS = {"بن", "ابن", "بنت", "ولد"}
LAT_CONNECTORS = {"bin", "ibn", "bint", "binti", "b", "s/o", "d/o"}
AR_COMPOUND_HEADS = {"عبد", "ابو", "ام"}
LAT_COMPOUND_HEADS = {"abd", "abdul", "abdel", "abdal", "abdol", "abdil", "abu", "abou", "abo", "umm", "um"}
LAT_ARTICLES = {"al", "el", "ul"}


@dataclass(frozen=True)
class Token:
    text: str          # normalised form
    script: str        # "ar" or "lat"


def tokenize(name: str) -> list[Token]:
    """Split a name into its parts: connectors dropped, compounds and articles joined."""
    if _HAS_ARABIC.search(name):
        words = _ARABIC_LETTERS.findall(normalize_arabic(name))
        out: list[str] = []
        i = 0
        while i < len(words):
            w = words[i]
            if w in AR_CONNECTORS and out:
                i += 1
                continue
            if (w in AR_COMPOUND_HEADS or w == "ال") and i + 1 < len(words):
                nxt = words[i + 1]
                if w == "ال":
                    w = nxt
                elif nxt == "ال" and i + 2 < len(words):  # عبد ال رحمن
                    w, i = w + "ال" + words[i + 2], i + 1
                else:
                    w = w + nxt
                i += 1
            out.append(w)
            i += 1
        return [Token(_strip_ar_article(w), "ar") for w in out]

    words = normalize_latin(name).split()
    out = []
    i = 0
    while i < len(words):
        w = words[i]
        if w in LAT_CONNECTORS and out:
            i += 1
            continue
        if w in LAT_COMPOUND_HEADS and i + 1 < len(words):
            nxt = words[i + 1]
            if nxt in LAT_ARTICLES and i + 2 < len(words):
                nxt, i = words[i + 2], i + 1
            w, i = (w if w.startswith("ab") and w != "abd" else "abdul" if w == "abd" else w) + nxt, i + 1
        elif w in LAT_ARTICLES and i + 1 < len(words):
            w, i = words[i + 1], i + 1
        out.append(w)
        i += 1
    if len(out) >= 2:
        out[-1] = _strip_lat_article(out[-1])
    return [Token(w, "lat") for w in out]


def _strip_ar_article(w: str) -> str:
    if w.startswith("ال") and len(w) >= 5 and w not in GIVEN_IDS:
        return w[2:]
    return w


def _strip_lat_article(w: str) -> str:
    for art in ("al", "el"):
        if w.startswith(art) and len(w) - len(art) >= 3:
            return w[len(art):]
    return w


# --- Lexicon ----------------------------------------------------------------

def _build_lexicon():
    given_ids: dict[str, str] = {}
    latin_index: dict[str, set[str]] = {}
    for table in (GIVEN_NAMES, FAMILY_NAMES):
        for ar, spellings in table.items():
            key = normalize_arabic(ar)
            if table is FAMILY_NAMES:
                key = "fam:" + key
            else:
                given_ids[key] = key
            for s in spellings.split():
                latin_index.setdefault(normalize_latin(s).replace(" ", ""), set()).add(key)
    return given_ids, latin_index


GIVEN_IDS, LATIN_INDEX = _build_lexicon()
FAMILY_IDS = {"fam:" + normalize_arabic(k) for k in FAMILY_NAMES}


def lexicon_ids(tok: Token) -> set[str]:
    """Lexicon entries this token can stand for (empty if the name is not in the lexicon)."""
    if tok.script == "ar":
        ids = set()
        if tok.text in GIVEN_IDS:
            ids.add(tok.text)
        if "fam:" + tok.text in FAMILY_IDS:
            ids.add("fam:" + tok.text)
        return ids
    return set(LATIN_INDEX.get(tok.text, ()))


def _bare(i: str) -> str:
    return i[4:] if i.startswith("fam:") else i


# --- Phonetic skeleton (fallback for names not in the lexicon) --------------

_AR_SKELETON = {
    "ب": "b", "ت": "t", "ث": "t", "ط": "t", "ج": "j", "ح": "h", "ه": "h", "خ": "x",
    "د": "d", "ذ": "d", "ض": "d", "ظ": "d", "ر": "r", "ز": "z", "س": "s", "ص": "s",
    "ش": "c", "ع": "", "غ": "g", "ف": "f", "ق": "k", "ك": "k", "ل": "l", "م": "m",
    "ن": "n", "و": "w", "ي": "y", "ا": "",
}
_LAT_DIGRAPHS = [("sh", "c"), ("kh", "x"), ("gh", "g"), ("th", "t"), ("dh", "d"), ("ph", "f"),
                 ("ch", "c"), ("ck", "k"), ("ou", "w"), ("oo", "w"), ("ee", "y"), ("ie", "y")]
_LAT_MAP = {"q": "k", "c": "k", "g": "k", "j": "j", "v": "f", "p": "b", "x": "ks", "e": "", "a": "",
            "i": "", "o": "", "u": "w"}


@lru_cache(maxsize=65536)
def skeleton(text: str, script: str) -> str:
    """Consonant skeleton shared by both scripts, e.g. محمد and Mohammed both give 'mhmd'."""
    if script == "ar":
        chars = [_AR_SKELETON.get(c, "") for c in text]
    else:
        s = text
        for a, b in _LAT_DIGRAPHS:
            s = s.replace(a, b.upper())
        chars = [c.lower() if c.isupper() else _LAT_MAP.get(c, c) for c in s]
    out = "".join(chars)
    # w and y are vowels inside a name (Yousef / يوسف, Saeed / سعيد); keep them only at the start.
    out = out[:1] + out[1:].replace("w", "").replace("y", "") if out else out
    out = re.sub(r"(.)\1+", r"\1", out)
    if len(out) > 2 and out.endswith("h"):  # final ه/ة and silent h: Abdullah / Abdulla
        out = out[:-1]
    return out


# Sounds that English spellings use interchangeably cost half a substitution:
# "th" is written for both ث and ظ/ذ (Othman, Thafer / Dhafer).
_HALF_COST = {frozenset("td")}


def _lev(a: str, b: str) -> float:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            sub = 0 if ca == cb else 0.5 if frozenset((ca, cb)) in _HALF_COST else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + sub))
        prev = cur
    return prev[-1]


def _ratio(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return 1 - _lev(a, b) / max(len(a), len(b))


# --- Token and name similarity ---------------------------------------------

def token_similarity(a: Token, b: Token) -> tuple[float, str]:
    """Similarity of two name parts in [0, 1], with the reason."""
    if a.script == b.script and a.text == b.text:
        return 1.0, "same"
    ids_a, ids_b = lexicon_ids(a), lexicon_ids(b)
    if ids_a and ids_b:
        if {_bare(i) for i in ids_a} & {_bare(i) for i in ids_b}:
            return 1.0, "lexicon"
        return 0.0, "lexicon_different"
    sk = _ratio(skeleton(a.text, a.script), skeleton(b.text, b.script))
    # Spelling similarity can confirm a match but must not override a different
    # consonant: Hatem and Hazem look alike in English and are different names.
    if a.script == b.script and sk >= TOKEN_ACCEPT:
        sk = max(sk, _ratio(a.text, b.text))
    return sk, "skeleton"


@dataclass
class Match:
    score: float
    tokens_a: list[str]
    tokens_b: list[str]
    pairs: list[tuple[str, str, float, str]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    @property
    def is_match(self) -> bool:
        return self.score >= THRESHOLD

    def as_dict(self) -> dict:
        return {
            "score": round(self.score, 3),
            "match": self.is_match,
            "tokens_a": self.tokens_a,
            "tokens_b": self.tokens_b,
            "pairs": [{"a": a, "b": b, "similarity": round(s, 3), "how": h} for a, b, s, h in self.pairs],
            "notes": self.reasons,
        }


THRESHOLD = 0.82
TOKEN_ACCEPT = 0.75


def compare(name_a: str, name_b: str) -> Match:
    """Compare two person names. ``Match.score`` is in [0, 1]; ``Match.is_match`` uses 0.82."""
    ta, tb = tokenize(name_a), tokenize(name_b)
    m, n = len(ta), len(tb)
    res = Match(0.0, [t.text for t in ta], [t.text for t in tb])
    if not m or not n:
        res.reasons.append("empty name")
        return res

    sims = [[token_similarity(x, y) for y in tb] for x in ta]

    # Order-preserving alignment that may skip parts (a missing father or
    # grandfather name is normal); maximise the total similarity of accepted pairs.
    best = [[0.0] * (n + 1) for _ in range(m + 1)]
    move = [[None] * (n + 1) for _ in range(m + 1)]
    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            options = [(best[i + 1][j], "skip_a"), (best[i][j + 1], "skip_b")]
            s = sims[i][j][0]
            if s >= TOKEN_ACCEPT:
                options.append((s + best[i + 1][j + 1], "pair"))
            best[i][j], move[i][j] = max(options, key=lambda o: o[0])
    i = j = 0
    matched: list[tuple[int, int]] = []
    while i < m and j < n:
        mv = move[i][j]
        if mv == "pair":
            matched.append((i, j))
            res.pairs.append((ta[i].text, tb[j].text, sims[i][j][0], sims[i][j][1]))
            i, j = i + 1, j + 1
        elif mv == "skip_a":
            i += 1
        else:
            j += 1

    total = sum(sims[i][j][0] for i, j in matched)
    shorter, longer = min(m, n), max(m, n)
    score = total / shorter
    score *= 0.88 + 0.12 * (len(matched) / longer)

    # The first part is the person's own name: it must agree.
    if not matched or matched[0] != (0, 0):
        score *= 0.5
        res.reasons.append("first names differ")

    # Two different known names in the same slot point to a different person, not an omission.
    a_left = {i for i in range(m)} - {i for i, _ in matched}
    b_left = {j for j in range(n)} - {j for _, j in matched}
    for i in a_left:
        for j in b_left:
            if sims[i][j][1] == "lexicon_different" and abs(i / max(m - 1, 1) - j / max(n - 1, 1)) <= 0.34:
                score *= 0.8
                res.reasons.append(f"conflicting names: {ta[i].text} / {tb[j].text}")
                break
        else:
            continue
        break

    res.score = max(0.0, min(1.0, score))
    return res


def is_match(name_a: str, name_b: str, threshold: float = THRESHOLD) -> bool:
    return compare(name_a, name_b).score >= threshold
