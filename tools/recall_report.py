"""How well Seven Seconds places what people say they remember.

Written recalls over four fictional resumes. All of recall_cases.yaml was read
while tuning (`dev`); recall_held.yaml was written afterwards by someone who had
not seen the matcher (`held`), and is only counted.

    python -m tools.recall_report            # counts for both sets
    python -m tools.recall_report --show     # every dev case that went wrong
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from jsa import glance

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def cases(half: str) -> list[dict]:
    path = FIXTURES / {"dev": "recall_cases.yaml", "held": "recall_held.yaml"}[half]
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def judge(case: dict) -> str:
    """right | missed (on the page, not placed) | wrong (placed on another
    line) | invented (placed, though the page doesn't say it)."""
    page = glance.stranger_page(case["resume"])
    lines, sure = glance.guess(case["said"], page)
    got, want = set(lines), set(case["lines"])
    if not sure:
        return "asked, rightly" if got & want else "asked, wrongly"
    if not want:
        return "invented" if got else "right"
    return "missed" if not got else "right" if got & want else "wrong"


def report(half: str) -> dict[str, int]:
    out = dict.fromkeys(("right", "asked, rightly", "asked, wrongly", "missed", "wrong", "invented"), 0)
    for case in cases(half):
        out[judge(case)] += 1
    return out


def main() -> int:
    if "--show" in sys.argv:
        for case in cases("dev"):
            if judge(case) != "right":
                page = glance.stranger_page(case["resume"])
                got = glance.find(case["said"], page)
                print(f"{judge(case):9}{case['said']!r} want {case['lines']} got {sorted(got)}")
                for n in case["lines"][:2]:
                    print("            ", page.lines[n].text)
        return 0
    for half in ("dev", "held"):
        n = report(half)
        print(f"{half}: {n['right']} of {sum(n.values())} right; {n['missed']} missed, "
              f"{n['wrong']} on the wrong line, {n['invented']} placed that the page doesn't say. "
              f"Asked \"this line?\": {n['asked, rightly']} rightly, {n['asked, wrongly']} wrongly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
