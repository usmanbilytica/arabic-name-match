"""Command line: arabic-name-match compare | pairs."""

from __future__ import annotations

import argparse
import csv
import json
import sys

from . import __version__
from .core import THRESHOLD, compare


def cmd_compare(args) -> int:
    m = compare(args.name_a, args.name_b)
    if args.json:
        print(json.dumps(m.as_dict(), ensure_ascii=False, indent=2))
    else:
        verdict = "SAME PERSON (likely)" if m.score >= args.threshold else "DIFFERENT"
        print(f"{verdict}  score {m.score:.2f}")
        print(f"  parts A: {' · '.join(m.tokens_a)}")
        print(f"  parts B: {' · '.join(m.tokens_b)}")
        for a, b, s, how in m.pairs:
            print(f"  {a:>16} ↔ {b:<16} {s:.2f} ({how})")
        for note in m.reasons:
            print(f"  note: {note}")
    return 0 if m.score >= args.threshold else 1


def cmd_pairs(args) -> int:
    with open(args.file, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for col in (args.a, args.b):
            if col not in (reader.fieldnames or []):
                raise SystemExit(f"Column {col!r} not found. Columns: {', '.join(reader.fieldnames or [])}")
        fields = list(reader.fieldnames) + ["name_score", "same_person"]
        out = csv.DictWriter(sys.stdout, fieldnames=fields)
        out.writeheader()
        for row in reader:
            m = compare(row[args.a] or "", row[args.b] or "")
            row["name_score"] = f"{m.score:.3f}"
            row["same_person"] = "yes" if m.score >= args.threshold else "no"
            out.writerow(row)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="arabic-name-match",
                                description="Match person names across Arabic and English spellings.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compare", help="compare two names")
    c.add_argument("name_a")
    c.add_argument("name_b")
    c.add_argument("--threshold", type=float, default=THRESHOLD)
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_compare)

    pr = sub.add_parser("pairs", help="score two name columns of a CSV, row by row (writes CSV to stdout)")
    pr.add_argument("file")
    pr.add_argument("--a", required=True, help="first name column")
    pr.add_argument("--b", required=True, help="second name column")
    pr.add_argument("--threshold", type=float, default=THRESHOLD)
    pr.set_defaults(func=cmd_pairs)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
