"""Score arabic-name-match and two common baselines on benchmark/pairs.csv.

Baselines get their most accurate threshold, chosen on the same data (an
advantage they would not have in production). arabic-name-match uses its
fixed default threshold.

    python benchmark/evaluate.py            # table
    python benchmark/evaluate.py --errors   # also list the pairs it gets wrong
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arabic_name_match import THRESHOLD, compare  # noqa: E402
from arabic_name_match.core import normalize_arabic, normalize_latin  # noqa: E402

HERE = Path(__file__).resolve().parent

# Letter-by-letter Arabic to Latin, the way most ad-hoc pipelines do it.
_TRANSLIT = {
    "ا": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "h", "خ": "kh", "د": "d", "ذ": "dh",
    "ر": "r", "ز": "z", "س": "s", "ش": "sh", "ص": "s", "ض": "d", "ط": "t", "ظ": "dh", "ع": "a",
    "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "w",
    "ي": "y", " ": " ",
}


def _plain(name: str) -> str:
    return " ".join(sorted(normalize_latin(name).split()))


def _translit(name: str) -> str:
    name = normalize_arabic(name)
    return " ".join(sorted(normalize_latin("".join(_TRANSLIT.get(c, c) for c in name)).split()))


def _has_arabic(s: str) -> bool:
    return any("\u0600" <= c <= "\u06ff" for c in s)


def fuzzy(a: str, b: str) -> float:
    return SequenceMatcher(None, _plain(a), _plain(b)).ratio()


def translit_fuzzy(a: str, b: str) -> float:
    return SequenceMatcher(None, _translit(a), _translit(b)).ratio()


def ours(a: str, b: str) -> float:
    return compare(a, b).score


def metrics(preds, labels):
    tp = sum(p and y for p, y in zip(preds, labels))
    fp = sum(p and not y for p, y in zip(preds, labels))
    fn = sum((not p) and y for p, y in zip(preds, labels))
    acc = sum(p == y for p, y in zip(preds, labels)) / len(labels)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1, "false_matches": fp, "missed": fn}


def best_threshold(scores, labels):
    """The threshold with the highest accuracy on this data (ties: the lower one)."""
    cands = sorted(set(scores)) + [1.01]
    return max(cands, key=lambda t: (metrics([s >= t for s in scores], labels)["accuracy"], -t))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--errors", action="store_true")
    ap.add_argument("--english-only", action="store_true",
                    help="only pairs where both names are in English letters")
    ap.add_argument("--json", type=Path, help="write results to this file")
    args = ap.parse_args()

    rows = list(csv.DictReader((HERE / "pairs.csv").open(encoding="utf-8")))
    if args.english_only:
        rows = [r for r in rows if not _has_arabic(r["name_a"] + r["name_b"])]
    labels = [r["same_person"] == "1" for r in rows]
    methods = {
        "Fuzzy string match (difflib, token-sorted)": fuzzy,
        "Transliterate, then fuzzy match": translit_fuzzy,
        "arabic-name-match": ours,
    }
    results = {}
    for name, fn in methods.items():
        scores = [fn(r["name_a"], r["name_b"]) for r in rows]
        thr = THRESHOLD if fn is ours else best_threshold(scores, labels)
        preds = [s >= thr for s in scores]
        cats = defaultdict(list)
        for r, p, y in zip(rows, preds, labels):
            cats[r["category"]].append(p == y)
        results[name] = {
            "threshold": round(thr, 3),
            **{k: round(v, 3) if isinstance(v, float) else v for k, v in metrics(preds, labels).items()},
            "by_category": {c: round(sum(v) / len(v), 3) for c, v in sorted(cats.items())},
            "_preds": preds,
            "_scores": scores,
        }

    cats = sorted({r["category"] for r in rows})
    print(f"{len(rows)} labelled pairs ({sum(labels)} same person, {len(labels) - sum(labels)} different)\n")
    print("| Method | Threshold | Accuracy | Precision | Recall | F1 | False matches | Missed |")
    print("|---|---|---|---|---|---|---|---|")
    for name, r in results.items():
        print(f"| {name} | {r['threshold']} | {r['accuracy']:.1%} | {r['precision']:.1%} | {r['recall']:.1%} "
              f"| {r['f1']:.3f} | {r['false_matches']} | {r['missed']} |")
    print("\nAccuracy by category\n")
    print("| Method | " + " | ".join(cats) + " |")
    print("|---|" + "---|" * len(cats))
    for name, r in results.items():
        print(f"| {name} | " + " | ".join(f"{r['by_category'][c]:.0%}" for c in cats) + " |")

    if args.errors:
        r = results["arabic-name-match"]
        print("\narabic-name-match errors\n")
        for row, p, y, s in zip(rows, r["_preds"], labels, r["_scores"]):
            if p != y:
                kind = "false match" if p else "missed"
                print(f"- {kind} ({s:.2f}, {row['category']}): {row['name_a']} | {row['name_b']}")

    if args.json:
        clean = {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in results.items()}
        args.json.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
