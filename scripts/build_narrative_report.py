#!/usr/bin/env python3
"""Build radar report JSON stats from raw collection (helper for automation)."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_views(v: str) -> float:
    v = (v or "").strip().upper().replace(" ", "")
    if not v:
        return 0.0
    mul = 1.0
    if v.endswith("K"):
        mul = 1000
        v = v[:-1]
    elif v.endswith("M"):
        mul = 1_000_000
        v = v[:-1]
    try:
        return float(v.replace(",", ".")) * mul
    except ValueError:
        return 0.0


def score_post(p: dict, topic_mentions: Counter) -> tuple[int, int]:
    text = p.get("text") or ""
    ch = p.get("channel") or ""
    views = parse_views(str(p.get("views") or ""))
    views_proxy = min(3, views / 50_000) if views else 0
    topic_hits = 0
    for kw in (
        "перемири",
        "IMOEX",
        "акци",
        "ОФЗ",
        "облигац",
        "рубл",
        "ставк",
        "ЦБ",
        "нефт",
        "газ",
        "дивид",
        "IPO",
        "санкц",
        "ликвид",
        "Мосбирж",
    ):
        if re.search(kw, text, re.I):
            topic_hits += 1
    heat = min(5, round(topic_hits / 3 + views_proxy + 1))
    neg = len(re.findall(r"удар|санкц|дефолт|паден|риск|слаб|минус|обвал|угроз", text, re.I))
    pos = len(re.findall(r"рост|отскок|рекорд|плюс|восстанов|максим", text, re.I))
    tone = max(-5, min(5, pos - neg))
    if "геополит" in text or "перемири" in text:
        tone = min(tone, -1)
    topic_mentions[ch] += 1
    return heat, tone


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    args = ap.parse_args()
    raw_path = ROOT / "radar" / "raw" / f"{args.date}.json"
    data = json.loads(raw_path.read_text(encoding="utf-8"))
    posts = data["posts"]
    topic_mentions: Counter = Counter()
    scored = []
    for p in posts:
        heat, tone = score_post(p, topic_mentions)
        scored.append({**p, "heat": heat, "tone": tone})
    scored.sort(key=lambda x: (x["heat"], parse_views(str(x.get("views") or ""))), reverse=True)
    out = {
        "meta": data.get("meta"),
        "post_count": len(posts),
        "channels_with_posts": len({p["channel"] for p in posts}),
        "top_posts": scored[:12],
    }
    path = ROOT / "radar" / "reports" / f"{args.date}.stats.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())