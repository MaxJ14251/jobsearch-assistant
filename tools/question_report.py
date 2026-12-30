"""What the "Have you ever ...?" bank matches in the fictional postings.

The postings were written by agents that had not seen the bank, and are split
in two: patterns may be improved by reading the `dev` half; the `held` half is
only for measuring, so the figure isn't flattered by the tuning.

    python -m tools.question_report                    # counts for both halves
    python -m tools.question_report --show tech        # dev lines each tech question matches
    python -m tools.question_report --missed           # dev lines no question matches
"""

from __future__ import annotations

import argparse

import yaml

from jsa import demo
from jsa import experience as xp
from jsa.config import RESOURCES
from jsa.listing import coverage


def sentences(half: str) -> list[str]:
    out = []
    for i, p in enumerate(demo.postings()):
        if (i % 2 == 0) == (half == "dev"):
            out += [xp._MARKER.sub("", r.text) for r in coverage(p["description"], ["\0"])]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--show", choices=("people", "work", "tech"))
    ap.add_argument("--missed", action="store_true")
    args = ap.parse_args()
    if args.show:
        for e in yaml.safe_load((RESOURCES / f"experiences_{args.show}.yaml").read_text("utf-8")):
            hit = [s for s in sentences("dev") if xp.bank()[e["id"]].asked_by(s)]
            print(f"\n{e['id']} | {e['ask']} | {len(hit)}")
            for s in hit:
                print("   ", s)
        return 0
    if args.missed:
        print("\n".join(s for s in sentences("dev") if not xp._asks(s)))
        return 0
    for half in ("dev", "held"):
        rows = sentences(half)
        n = sum(1 for s in rows if xp._asks(s))
        print(f"{half}: {n} of {len(rows)} requirement lines have a question ({n / len(rows):.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
