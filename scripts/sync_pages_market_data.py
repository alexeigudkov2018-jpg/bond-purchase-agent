#!/usr/bin/env python3
"""Merge fresher market CSVs from a git ref (usually pages/main) into the working tree.

Used by publish_github_pages.sh so feature deploys cannot clobber candle/KPI rows
that the scheduled Update Market Terminal Action already wrote to GitHub Pages.
"""
from __future__ import annotations

import argparse
import csv
import io
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKET_RELPATHS = (
    "data/clean/prices_daily.csv",
    "data/clean/candles_extra_daily.csv",
    "data/clean/indices_daily.csv",
)


def _date_col(fields: list[str] | None) -> str | None:
    if not fields:
        return None
    return next((c for c in fields if c and c.lower() in ("date", "tradedate", "time")), None)


def _tick_col(fields: list[str] | None) -> str | None:
    if not fields:
        return None
    return next(
        (c for c in fields if c and c.lower() in ("ticker", "secid", "symbol", "index")),
        None,
    )


def max_trade_date(text: str) -> str:
    if not text.strip():
        return ""
    reader = csv.DictReader(io.StringIO(text))
    date_col = _date_col(reader.fieldnames)
    if not date_col:
        return ""
    latest = ""
    for row in reader:
        value = (row.get(date_col) or "").strip()
        if value > latest:
            latest = value
    return latest


def merge_market_csv(local_text: str, remote_text: str) -> tuple[str, str]:
    """Union rows by (ticker, date). Prefer the side whose file has the newer max date.

    Returns (merged_csv_text, note).
    """
    local_max = max_trade_date(local_text)
    remote_max = max_trade_date(remote_text)
    if not remote_text.strip():
        return local_text, f"remote empty; keep local max={local_max or '—'}"
    if not local_text.strip():
        return remote_text, f"local empty; take remote max={remote_max or '—'}"

    prefer_remote = remote_max >= local_max
    first_text, second_text = (local_text, remote_text) if prefer_remote else (remote_text, local_text)
    # Load preferred second so it wins on key conflicts.
    first = list(csv.DictReader(io.StringIO(first_text)))
    second = list(csv.DictReader(io.StringIO(second_text)))
    fields = list(csv.DictReader(io.StringIO(second_text if prefer_remote else local_text)).fieldnames or [])
    if not fields:
        fields = list(csv.DictReader(io.StringIO(first_text)).fieldnames or [])
    date_col = _date_col(fields)
    tick_col = _tick_col(fields)
    if not date_col or not tick_col:
        chosen = remote_text if prefer_remote else local_text
        return chosen, f"no ticker/date cols; whole-file prefer={'remote' if prefer_remote else 'local'} max={max(remote_max, local_max)}"

    by_key: dict[tuple[str, str], dict[str, str]] = {}
    for row in first + second:
        key = ((row.get(tick_col) or "").strip(), (row.get(date_col) or "").strip())
        if not key[0] or not key[1]:
            continue
        # Normalize to field set.
        by_key[key] = {c: row.get(c, "") for c in fields}

    merged = sorted(by_key.values(), key=lambda r: (r.get(tick_col, ""), r.get(date_col, "")))
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(merged)
    note = (
        f"merged local_max={local_max or '—'} remote_max={remote_max or '—'} "
        f"prefer={'remote' if prefer_remote else 'local'} rows={len(merged)}"
    )
    return buf.getvalue(), note


def git_show(ref: str, relpath: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "show", f"{ref}:{relpath}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        print(f"sync: git show failed: {exc}", file=sys.stderr)
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def sync_from_ref(ref: str, apply: bool = True) -> int:
    changed = 0
    for relpath in MARKET_RELPATHS:
        path = ROOT / relpath
        remote = git_show(ref, relpath)
        if remote is None:
            print(f"sync: skip {relpath} (missing on {ref})")
            continue
        local = path.read_text(encoding="utf-8") if path.exists() else ""
        merged, note = merge_market_csv(local, remote)
        local_max = max_trade_date(local)
        merged_max = max_trade_date(merged)
        if merged == local:
            print(f"sync: ok {relpath} unchanged ({note})")
            continue
        print(f"sync: update {relpath} {local_max or '—'} → {merged_max or '—'} ({note})")
        if apply:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(merged, encoding="utf-8")
        changed += 1
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="pages/main", help="git ref to read market CSVs from")
    parser.add_argument("--dry-run", action="store_true", help="print actions without writing")
    args = parser.parse_args(argv)
    changed = sync_from_ref(args.ref, apply=not args.dry_run)
    print(f"sync: done changed={changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
