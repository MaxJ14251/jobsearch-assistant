"""The model-call ledger: what every model call cost, never what it said (plan 26).

`llm.complete` hands `record()` one row per HTTP attempt, success or failure,
so retries and fallbacks are counted too. A row holds the purpose (tailor,
letter, prep...), the model, the token counts the provider reported, the
attempt's latency and whether it worked. No prompt or reply text is ever
stored; a test holds the table to its columns.

Recording never fails a model call: `llm._record` catches any error here,
logs a warning, and keeps counting that call against the cap in-process.
Each row opens and closes its own short connection, so the dashboard's
request threads and enrichment's worker threads can all record at once.

`jsa usage` reads it back. Dollar figures appear only when the owner sets
prices in .env, and are labelled an estimate.

The same rows hold the daily cap (2026-12-03): before every HTTP attempt,
`llm.complete` asks `check()` whether today's count, by the owner's local
calendar day as `jsa usage` shows it, leaves room for one more call.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from . import db
from .words import plural

COLUMNS = ("purpose", "model", "prompt_tokens", "completion_tokens", "total_tokens",
           "latency_s", "attempt", "fell_back", "ok", "error_kind")
# A day with more calls than this gets a line from `jsa doctor`. Turbo's daily
# limit is 20 jobs; a resume and a letter each take one to three calls, so a
# full Turbo day is about 120. Two hundred is past any planned day.
USAGE_WARN_CALLS = 200
PRICE_IN_ENV, PRICE_OUT_ENV = "JSA_PRICE_IN_PER_MTOK", "JSA_PRICE_OUT_PER_MTOK"
GROUPINGS = ("purpose", "model", "day")
# Model calls a local day, every purpose, retries and fallbacks included.
# Found 2026-11-17: nothing enforced the 20 the docs promised, and 22 calls
# landed on one UTC day (17 on the owner's 16th, 5 on the 17th). An owner who
# wants a bigger Turbo day raises it in .env; nothing else changes it.
DAILY_CALL_CAP = 20
CAP_ENV = "JSA_DAILY_CALL_CAP"
# Seconds to wait for another writer before the cap's read gives up (and
# refuses the call), and before a row's write gives up (and says so).
CHECK_TIMEOUT_S = 5
RECORD_TIMEOUT_S = 5


def stamp(when: datetime | None = None) -> str:
    return (when or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(row: dict[str, Any], db_path: Path | None = None) -> None:
    """One attempt. Writes only to a tracker that already exists."""
    from . import config
    path = Path(db_path or config.DB_PATH)
    if not path.exists():
        return
    con = sqlite3.connect(path, timeout=RECORD_TIMEOUT_S)
    try:
        con.execute(
            f"INSERT INTO model_calls (at, {', '.join(COLUMNS)}) "
            f"VALUES (?{', ?' * len(COLUMNS)})",
            (row.get("at") or stamp(), *(_value(row, c) for c in COLUMNS)))
        con.commit()
    finally:
        con.close()


def _value(row: dict[str, Any], column: str) -> Any:
    value = row.get(column)
    if column in ("fell_back", "ok"):
        return int(bool(value))
    if column in ("prompt_tokens", "completion_tokens", "total_tokens", "attempt"):
        return int(value or 0)
    if column == "latency_s":
        return float(value or 0)
    return value


class Recorder:
    """`llm.recorder`: writes each attempt, and before each one holds the cap."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path

    def __call__(self, row: dict[str, Any]) -> None:
        record(row, self.db_path)

    def admit(self, pending: int = 0, unrecorded: tuple[str, ...] = ()) -> None:
        check(pending, self.db_path, unrecorded)


def install(db_path: Path | None = None):
    """Point `llm.recorder` here; returns what it was, to put back."""
    from . import llm
    previous = llm.recorder
    llm.recorder = Recorder(db_path)
    return previous


def daily_cap() -> int:
    text = (os.environ.get(CAP_ENV) or "").strip()
    return int(text) if text.isdigit() else DAILY_CALL_CAP


def _now() -> datetime:
    return datetime.now(timezone.utc)


def today() -> date:
    """The owner's local calendar day, the one `jsa usage` counts."""
    return db.local_date(stamp(_now()))


def count_on(day: date, con: sqlite3.Connection) -> int:
    """Calls on one local day, strictly: an older tracker with no table is 0,
    any other failure to read (a lock, a damaged file) raises. `on_day` reads
    a failure as no rows, which a cap must never do (review, 2026-12-03)."""
    since = stamp(datetime.combine(day, datetime.min.time()).astimezone(timezone.utc)
                  - timedelta(days=1))
    try:
        stamps = con.execute("SELECT at FROM model_calls WHERE at >= ?", (since,)).fetchall()
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc):
            return 0
        raise
    return sum(db.local_date(s[0]) == day for s in stamps)


def used_today(con: sqlite3.Connection) -> int | None:
    """Today's count for display, or None when it can't be read (never 0)."""
    try:
        return count_on(today(), con)
    except sqlite3.Error:
        return None


def check(pending: int = 0, db_path: Path | None = None,
          unrecorded: tuple[str, ...] = ()) -> None:
    """Raise llm.CallCapReached when one more call would pass today's cap.

    `pending` is calls this process sent and hasn't recorded (still out, or
    their row failed to write), so two threads at 19 can't both go. With no
    tracker there is nothing to count. A count that can't be read refuses
    the call: the exec spends unattended, so this fails closed."""
    from . import config, llm
    path = Path(db_path or config.DB_PATH)
    if not path.exists():
        return
    day = today()
    try:
        con = sqlite3.connect(path, timeout=CHECK_TIMEOUT_S)
        try:
            used = count_on(day, con)
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise llm.CallCapReached(
            f"couldn't read today's model-call count ({exc}), so the call was not "
            "made. Anything already finished is kept; try again when the tracker is "
            "free.") from exc
    used += sum(db.local_date(s) == day for s in unrecorded)
    cap = daily_cap()
    if used + pending >= cap:
        running = f" ({pending} more running)" if pending else ""
        raise llm.CallCapReached(
            f"today's model-call cap is reached: {used} of {cap} calls used on "
            f"{day.isoformat()}{running}, your local day. This call was not made; "
            "anything already finished is kept. `jsa usage --days 1` lists them, "
            "and the count starts again tomorrow.")


@dataclass
class Spent:
    calls: int = 0
    failed: int = 0
    fell_back: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    group: str = ""

    def line(self) -> str:
        text = plural(self.calls, "model call")
        if self.tokens_in or self.tokens_out:
            text += f", {self.tokens_in:,} tokens in / {self.tokens_out:,} out"
        if self.failed:
            text += f", {self.failed} failed"
        if self.fell_back:
            text += f", {self.fell_back} on a fallback model"
        return text


def _connect(con: sqlite3.Connection | None):
    return con if con is not None else db.connect()


def _rows(con: sqlite3.Connection, since: str, purpose: str | None = None) -> list:
    try:
        sql = "SELECT * FROM model_calls WHERE at >= ?"
        args: list[Any] = [since]
        if purpose:
            sql += " AND purpose = ?"
            args.append(purpose)
        return con.execute(sql, args).fetchall()
    except sqlite3.OperationalError:          # an older tracker: no table yet
        return []


def _add(spent: Spent, row) -> Spent:
    spent.calls += 1
    spent.failed += 0 if row["ok"] else 1
    spent.fell_back += int(row["fell_back"])
    spent.tokens_in += row["prompt_tokens"]
    spent.tokens_out += row["completion_tokens"]
    return spent


def since(started: str, purpose: str | None = None,
          con: sqlite3.Connection | None = None) -> Spent:
    own = con is None
    con = _connect(con)
    try:
        spent = Spent()
        for row in _rows(con, started, purpose):
            _add(spent, row)
        return spent
    finally:
        if own:
            con.close()


def on_day(day: date, con: sqlite3.Connection | None = None) -> Spent:
    """One local calendar day."""
    own = con is None
    con = _connect(con)
    try:
        spent = Spent(group=day.isoformat())
        for row in _rows(con, stamp(datetime.combine(day, datetime.min.time())
                                    .astimezone(timezone.utc) - timedelta(days=1))):
            if db.local_date(row["at"]) == day:
                _add(spent, row)
        return spent
    finally:
        if own:
            con.close()


@dataclass
class Usage:
    rows: list[Spent] = field(default_factory=list)
    total: Spent = field(default_factory=Spent)
    no_token_counts: bool = False
    price_in: float | None = None
    price_out: float | None = None

    def cost(self, spent: Spent) -> float | None:
        if self.price_in is None or self.price_out is None:
            return None
        return (spent.tokens_in * self.price_in + spent.tokens_out * self.price_out) / 1e6


def _price(name: str) -> float | None:
    text = (os.environ.get(name) or "").strip().lstrip("$")
    try:
        return float(text) if text else None
    except ValueError:
        return None


def usage(con: sqlite3.Connection, days: int = 7, by: str = "purpose",
          today: date | None = None) -> Usage:
    """Totals over the last `days` local days, grouped by purpose, model or day."""
    if by not in GROUPINGS:
        raise ValueError(f"group by one of {', '.join(GROUPINGS)}")
    today = today or date.today()
    first = today - timedelta(days=days - 1)
    rows = [r for r in _rows(con, stamp(datetime.combine(first, datetime.min.time())
                                        .astimezone(timezone.utc) - timedelta(days=1)))
            if (db.local_date(r["at"]) or today) >= first]
    groups: dict[str, Spent] = {}
    out = Usage(price_in=_price(PRICE_IN_ENV), price_out=_price(PRICE_OUT_ENV))
    for r in rows:
        key = (r["purpose"] if by == "purpose" else r["model"] if by == "model"
               else str(db.local_date(r["at"])))
        _add(groups.setdefault(key, Spent(group=key)), r)
        _add(out.total, r)
    out.rows = sorted(groups.values(), key=lambda s: (s.group if by == "day" else -s.calls,
                                                      s.group))
    ok = [r for r in rows if r["ok"]]
    out.no_token_counts = bool(ok) and not any(r["total_tokens"] for r in ok)
    return out
