#!/usr/bin/env python3
"""Batch-collect TG/MAX public previews for NARRATIVE RADAR."""

from __future__ import annotations

import argparse
import datetime as dt
import html as html_lib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "radar" / "cache" / "channels.json"
RAW_DIR = ROOT / "radar" / "raw"
UA = {"User-Agent": "Mozilla/5.0"}
MSK = dt.timezone(dt.timedelta(hours=3))

TG_OFFICIAL = [
    "cbr_official",
    "minfin_gov",
    "moex",
    "interfaxonline",
    "rian_ru",
    "tass_agency",
    "prime_agency",
    "finmarket_news",
    "rbc_news",
    "rbc_quote",
    "kommersant",
    "vedomosti",
    "forbesrussia",
    "thebell_io",
    "frank_media",
]
TG_ANALYTICS = [
    "banksta",
    "markettwits",
    "selfinvestor",
    "bitkogan",
    "spydell_finance",
    "economics",
    "economika",
    "russianmacro",
    "investfuture",
    "if_stocks",
    "smartlabru",
    "finanzru",
    "profinansy",
    "cbonds",
    "dohod",
    "mmibonds",
    "bonds",
    "akatov",
    "gostevinwest",
    "if_market",
    "marketoverview",
    "stock_and_bonds",
    "ofz_news",
    "ru_bonds",
]
TG_BROKERS = [
    "tinkoff_invest",
    "bcs_express",
    "finam_official",
    "alfainvestments",
    "sberinvesticii",
    "vtbinvestments",
    "aton",
    "kitfinance",
    "open_broker",
    "psb_invest",
]
TG_MIRRORS = ["minfin", "centralbank_russia", "stocksi", "if_bonds", "moscowexchange"]

MAX_CHANNELS = [
    "moex",
    "RBC",
    "selfinvestor",
    "kommersant",
    "vedomosti",
    "ifax_go",
    "sber",
    "banksta",
    "bondsmartlab",
    "birzhevikbondsofficial1",
    "bonds_T",
    "invest_amn",
    "channel_kupon_dohod",
    "channel_Bond1",
    "id501305111423_biz",
]

TOP_7D_DEFAULT = [
    "markettwits",
    "rbc_news",
    "banksta",
    "selfinvestor",
    "tass_agency",
    "kommersant",
    "thebell_io",
    "channel_Bond1",
    "invest_amn",
]


def load_cache() -> dict:
    if CACHE.exists():
        try:
            return json.loads(CACHE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"dead": {}}


def save_cache(cache: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def is_dead(cache: dict, key: str, now: dt.datetime) -> bool:
    rec = cache.get("dead", {}).get(key)
    if not rec:
        return False
    until = rec.get("until")
    if not until:
        return False
    try:
        end = dt.datetime.fromisoformat(until)
    except ValueError:
        return False
    return now < end


def mark_dead(cache: dict, key: str, reason: str, now: dt.datetime) -> None:
    cache.setdefault("dead", {})[key] = {
        "reason": reason,
        "until": (now + dt.timedelta(days=7)).isoformat(),
    }


def pick_channels(cache: dict, now: dt.datetime, budget: int) -> list[tuple[str, str]]:
    """Return list of (platform, channel_id) up to budget."""
    ordered: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(platform: str, ch: str) -> None:
        key = f"{platform}:{ch}"
        if ch in seen or is_dead(cache, key, now):
            return
        seen.add(ch)
        ordered.append((platform, ch))

    for ch in TG_OFFICIAL:
        add("TG", ch)
    top = []
    if CACHE.exists():
        try:
            data = json.loads(CACHE.read_text(encoding="utf-8"))
            top = data.get("top_7d", []) or TOP_7D_DEFAULT
        except json.JSONDecodeError:
            top = TOP_7D_DEFAULT
    else:
        top = TOP_7D_DEFAULT
    for ch in top:
        if ch in MAX_CHANNELS:
            add("MAX", ch)
        else:
            add("TG", ch)
    for ch in TG_ANALYTICS + TG_MIRRORS + TG_BROKERS:
        add("TG", ch)
    for ch in MAX_CHANNELS:
        add("MAX", ch)
    return ordered[:budget]


def parse_tg(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for m in soup.select("div.tgme_widget_message"):
        dp = m.get("data-post")
        if not dp:
            continue
        t = m.select_one("a.tgme_widget_message_date time")
        if not t:
            continue
        when = dt.datetime.fromisoformat(t["datetime"].replace("Z", "+00:00"))
        tx = m.select_one("div.tgme_widget_message_text")
        text = tx.get_text(" ", strip=True) if tx else ""
        views = m.select_one("span.tgme_widget_message_views")
        fwd = m.select_one("a.tgme_widget_message_forwarded_from_name")
        src_link = m.select_one("a.tgme_widget_message_forwarded_from_name")
        repost_url = ""
        if src_link and src_link.get("href"):
            repost_url = src_link["href"]
        post_id = dp.split("/")[-1]
        channel = dp.rsplit("/", 1)[0].split("/")[-1]
        out.append(
            {
                "channel": channel,
                "post_id": post_id,
                "dt": when,
                "text": text,
                "views": views.get_text() if views else "",
                "fwd": fwd.get_text() if fwd else "",
                "url": f"https://t.me/{channel}/{post_id}",
                "repost_url": repost_url,
            }
        )
    return out


def fetch_tg(ch: str, start_utc: dt.datetime, timeout: float) -> tuple[str, str, list[dict]]:
    posts: list[dict] = []
    before = None
    status = "ok"
    session = requests.Session()
    for _ in range(30):
        url = f"https://t.me/s/{ch}" + (f"?before={before}" if before else "")
        try:
            r = session.get(url, headers=UA, timeout=timeout, allow_redirects=False)
        except requests.RequestException as exc:
            status = f"err {str(exc)[:60]}"
            break
        if r.status_code != 200:
            status = f"http {r.status_code}"
            break
        ps = parse_tg(r.text)
        if not ps:
            break
        posts.extend(ps)
        mn = min(ps, key=lambda p: p["dt"])
        before = int(mn["post_id"])
        if mn["dt"] < start_utc:
            break
    posts = [p for p in posts if p["dt"] >= start_utc]
    return ch, status, posts


def max_get(url: str, need: str | None, timeout: float) -> str | None:
    for i in range(5):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            if r.status_code == 200 and (need is None or need in r.text):
                return r.text
        except requests.RequestException:
            pass
        time.sleep(2 + i)
    return None


def fetch_max(ch: str, start_msk: dt.datetime, timeout: float) -> tuple[str, str, list[dict]]:
    posts: list[dict] = []
    html_list = max_get(f"https://max.ru/{ch}", "ItemList", timeout)
    if not html_list:
        return ch, "no list", posts
    ids = re.findall(
        rf"https://max\.ru/{re.escape(ch)}/([A-Za-z0-9_\-]{{4,}})", html_list
    )
    seen: list[str] = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    for pid in seen:
        page = max_get(f"https://max.ru/{ch}/{pid}", "datePublished", timeout)
        if not page:
            continue
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', page)
        if not m:
            continue
        when = dt.datetime.fromisoformat(m.group(1))
        if when.tzinfo is None:
            when = when.replace(tzinfo=MSK)
        when_msk = when.astimezone(MSK)
        og = re.search(r'property="og:description"\s+content="([^"]*)"', page) or re.search(
            r'content="([^"]*)"\s+property="og:description"', page
        )
        text = html_lib.unescape(og.group(1)) if og else ""
        posts.append(
            {
                "channel": ch,
                "post_id": pid,
                "dt": when_msk,
                "text": text,
                "url": f"https://max.ru/{ch}/{pid}",
            }
        )
        time.sleep(0.35)
    posts = [p for p in posts if p["dt"] >= start_msk]
    return ch, "ok", posts


def to_row(platform: str, p: dict, source: str) -> dict:
    when = p["dt"]
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    time_msk = when.astimezone(MSK).strftime("%Y-%m-%d %H:%M")
    is_repost = bool(p.get("fwd") or p.get("repost_url"))
    return {
        "channel": p.get("channel") or "",
        "platform": platform,
        "time_msk": time_msk,
        "text": p.get("text") or "",
        "views": p.get("views") or "",
        "reactions": "",
        "url": p.get("url") or "",
        "is_repost": is_repost,
        "source": source or (p.get("repost_url") or p.get("fwd") or ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True, help="Report date YYYY-MM-DD")
    parser.add_argument(
        "--start-msk",
        help="Window start MSK ISO (default: previous day 06:05 MSK for weekday)",
    )
    parser.add_argument("--budget", type=int, default=25)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    report_day = dt.date.fromisoformat(args.date)
    now_msk = dt.datetime.now(MSK)
    if args.start_msk:
        start_msk = dt.datetime.fromisoformat(args.start_msk)
        if start_msk.tzinfo is None:
            start_msk = start_msk.replace(tzinfo=MSK)
    else:
        start_msk = dt.datetime(
            report_day.year, report_day.month, report_day.day, 6, 5, tzinfo=MSK
        ) - dt.timedelta(days=1)
    start_utc = start_msk.astimezone(dt.timezone.utc)

    cache = load_cache()
    picks = pick_channels(cache, now_msk, args.budget)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_json = RAW_DIR / f"{args.date}.json"
    out_log = RAW_DIR / f"{args.date}.log"

    rows: list[dict] = []
    log_lines: list[str] = [
        f"# collect {args.date} start_msk={start_msk.isoformat()} budget={len(picks)}"
    ]

    def work(item: tuple[str, str]) -> tuple[str, str, str, list[dict]]:
        platform, ch = item
        if platform == "TG":
            _, status, posts = fetch_tg(ch, start_utc, args.timeout)
            return platform, ch, status, posts
        _, status, posts = fetch_max(ch, start_msk, args.timeout)
        return platform, ch, status, posts

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(work, item): item for item in picks}
        for fut in as_completed(futs):
            platform, ch, status, posts = fut.result()
            key = f"{platform}:{ch}"
            log_lines.append(f"{platform}\t{ch}\t{status}\t{len(posts)}")
            if status.startswith("http 3") or status.startswith("http 302"):
                mark_dead(cache, key, status, now_msk)
            for p in posts:
                if platform == "TG":
                    p["channel"] = ch
                src = p.get("repost_url") or p.get("fwd") or ""
                rows.append(to_row(platform, p, src))

    rows.sort(key=lambda r: r["time_msk"])
    meta = {
        "date": args.date,
        "start_msk": start_msk.isoformat(),
        "end_msk": now_msk.isoformat(),
        "budget": len(picks),
        "channels": picks,
        "post_count": len(rows),
    }
    out_json.write_text(
        json.dumps({"meta": meta, "posts": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    out_log.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    save_cache(cache)
    print(f"Wrote {out_json} posts={len(rows)} channels={len(picks)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())