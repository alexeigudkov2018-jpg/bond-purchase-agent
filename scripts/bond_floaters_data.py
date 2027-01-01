"""Рейтинги AAA/AA, ставки и дневной срез флоатеров для вкладки «Флоатеры · AAA/AA»."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BONDS_DIR = ROOT / "data" / "bonds"
RATINGS_PATH = BONDS_DIR / "ratings.csv"
RATES_PATH = BONDS_DIR / "rates.csv"
FLOATERS_DAILY_PATH = BONDS_DIR / "floaters_daily.csv"
KEY_RATE_EVENTS = ROOT / "data" / "clean" / "key_rate_events.csv"

FLOATERS_DAILY_COLUMNS = (
    "date",
    "SECID",
    "SHORTNAME",
    "ytm",
    "key_rate",
    "ruonia_avg",
    "spread_key_bp",
    "spread_ruonia_bp",
    "issuer_key",
    "acra",
)


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        n = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return n if n == n else None  # NaN guard


def load_ratings(path: Path | None = None) -> list[dict[str, str]]:
    path = path or RATINGS_PATH
    if not path.exists():
        return []
    out: list[dict[str, str]] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("issuer_key") or "").strip():
                continue
            out.append({k: (row.get(k) or "").strip() for k in row})
    return out


def load_rates(path: Path | None = None) -> dict[str, Any]:
    path = path or RATES_PATH
    if not path.exists():
        return {"date": "", "key_rate": None, "ruonia_avg": None, "updated_at": ""}
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {"date": "", "key_rate": None, "ruonia_avg": None, "updated_at": ""}
    row = rows[-1]
    return {
        "date": row.get("date") or "",
        "key_rate": _num(row.get("key_rate")),
        "ruonia_avg": _num(row.get("ruonia_avg")),
        "updated_at": row.get("updated_at") or "",
    }


def update_rates_from_cbr(
    *,
    rates_path: Path | None = None,
    key_events_path: Path | None = None,
    ruonia_fallback: float = 15.5,
) -> dict[str, Any]:
    """Ключевая ставка — последняя rate_new из key_rate_events; RUONIA — заглушка, если нет ряда."""
    rates_path = rates_path or RATES_PATH
    key_events_path = key_events_path or KEY_RATE_EVENTS
    prev = load_rates(rates_path)
    key_rate = prev.get("key_rate")
    asof = prev.get("date") or ""

    if key_events_path.exists():
        with key_events_path.open(encoding="utf-8", newline="") as fh:
            events = list(csv.DictReader(fh))
        if events:
            last = events[-1]
            key_rate = _num(last.get("rate_new"))
            asof = last.get("date") or asof

    ruonia = prev.get("ruonia_avg")
    if ruonia is None:
        ruonia = ruonia_fallback

    today = date.today().isoformat()
    row = {
        "date": asof or today,
        "key_rate": key_rate,
        "ruonia_avg": ruonia,
        "updated_at": today,
    }
    rates_path.parent.mkdir(parents=True, exist_ok=True)
    with rates_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["date", "key_rate", "ruonia_avg", "updated_at"])
        writer.writeheader()
        writer.writerow(
            {
                "date": row["date"],
                "key_rate": "" if row["key_rate"] is None else row["key_rate"],
                "ruonia_avg": "" if row["ruonia_avg"] is None else row["ruonia_avg"],
                "updated_at": row["updated_at"],
            }
        )
    return row


def append_floaters_daily(rows: list[dict[str, Any]], path: Path | None = None) -> int:
    """Добавляет строки в floaters_daily.csv; дедуп по (date, SECID) — последняя побеждает."""
    path = path or FLOATERS_DAILY_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[tuple[str, str], dict[str, Any]] = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                d = row.get("date") or ""
                s = row.get("SECID") or ""
                if d and s:
                    existing[(d, s)] = row
    for row in rows:
        d = str(row.get("date") or "")
        s = str(row.get("SECID") or "")
        if not d or not s:
            continue
        existing[(d, s)] = {col: row.get(col, "") for col in FLOATERS_DAILY_COLUMNS}
    ordered = sorted(existing.values(), key=lambda r: (r.get("date", ""), r.get("SECID", "")))
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(FLOATERS_DAILY_COLUMNS))
        writer.writeheader()
        for row in ordered:
            writer.writerow({c: row.get(c, "") for c in FLOATERS_DAILY_COLUMNS})
    return len(ordered)


def build_bond_floaters_payload() -> dict[str, Any]:
    ratings = load_ratings()
    rates = update_rates_from_cbr()
    return {
        "ok": True,
        "ratings": ratings,
        "rates": rates,
        "ratings_n": len(ratings),
        "note": "Рейтинги AAA/AA из локального CSV (не ACRA API). RUONIA — заглушка 15.5% при отсутствии ряда.",
    }


def build_bond_floaters_for_dashboard() -> dict[str, Any]:
    try:
        return build_bond_floaters_payload()
    except OSError as exc:
        return {
            "ok": False,
            "ratings": load_ratings(),
            "rates": load_rates(),
            "note": f"soft-fail: {exc}",
        }


def _norm_grade(v: Any) -> str:
    s = str(v or "").upper().replace(" ", "")
    if s.startswith("AAA"):
        return "AAA"
    if s.startswith("AA"):
        return "AA"
    return s[:3]


def _is_aaa_aa_rating(row: dict[str, str]) -> bool:
    a = _norm_grade(row.get("acra"))
    e = _norm_grade(row.get("expert_ra"))
    return a in ("AAA", "AA") or e in ("AAA", "AA")


def _coupon_is_float(row: dict[str, Any]) -> bool:
    cpn = _num(row.get("COUPONPERCENT"))
    blob = " ".join(
        str(row.get(k) or "") for k in ("SHORTNAME", "NAME", "SECNAME", "BONDTYPE", "BONDSUBTYPE", "COUPON_DETAILS")
    ).lower()
    if cpn == -1:
        return True
    for token in ("флоатер", "перемен", "плавающ", "float", "пк"):
        if token in blob:
            return True
    return False


def _match_issuer_rating(row: dict[str, Any], ratings: list[dict[str, str]]) -> dict[str, str] | None:
    blob = " ".join(str(row.get(k) or "") for k in ("SHORTNAME", "SECNAME", "NAME")).lower()
    for r in ratings:
        key = (r.get("issuer_key") or "").lower()
        name = (r.get("issuer_name") or "").lower()
        if (key and key in blob) or (name and name in blob):
            if _is_aaa_aa_rating(r):
                return r
    return None


def _ofz_secid(secid: str) -> bool:
    s = (secid or "").upper()
    return s.startswith("SU") and len(s) >= 4 and s[2:4].isdigit()


def snapshot_floaters_aaa_rows(universe: dict[str, list[dict[str, Any]]] | None = None) -> list[dict[str, Any]]:
    """Снимок AAA/AA флоатеров при сборке дашборда (fallback без ISS в браузере)."""
    ratings = load_ratings()
    rates = load_rates()
    key_rate = _num(rates.get("key_rate"))
    ruonia = _num(rates.get("ruonia_avg"))
    merged: dict[str, dict[str, Any]] = {}
    try:
        if universe is not None:
            raw = universe
        else:
            from engine.moex import load_universe

            raw = load_universe()
    except Exception as exc:  # noqa: BLE001
        print(f"bondFloatersAaaSnapshot: soft-fail ({exc})")
        return []
    for board, rows in raw.items():
        for row in rows:
            secid = str(row.get("SECID") or "")
            if not secid:
                continue
            mkt = row.get("market") or {}
            yld = row.get("yields") or {}
            item = dict(row)
            item["board"] = board
            item["VALTODAY"] = _num(mkt.get("VALTODAY")) or 0
            item["YIELD"] = _num(yld.get("EFFECTIVEYIELD") if yld.get("EFFECTIVEYIELD") is not None else mkt.get("YIELD"))
            item["EFFECTIVEYIELD"] = _num(yld.get("EFFECTIVEYIELD"))
            item["DURATION"] = _num(yld.get("DURATION") if yld.get("DURATION") is not None else mkt.get("DURATION"))
            prev = merged.get(secid)
            if not prev:
                merged[secid] = item
            else:
                prev["VALTODAY"] = (prev.get("VALTODAY") or 0) + (item.get("VALTODAY") or 0)
                if prev.get("EFFECTIVEYIELD") is None and item.get("EFFECTIVEYIELD") is not None:
                    prev["EFFECTIVEYIELD"] = item["EFFECTIVEYIELD"]
    out: list[dict[str, Any]] = []
    for row in merged.values():
        if not _coupon_is_float(row):
            continue
        is_ofz = _ofz_secid(str(row.get("SECID") or ""))
        rating = _match_issuer_rating(row, ratings)
        if not rating and is_ofz:
            rating = {
                "issuer_key": "ofz_pk",
                "issuer_name": "Минфин РФ",
                "acra": "AAA",
                "expert_ra": "AAA",
                "forecast": "стабильный",
            }
        if not rating:
            continue
        ytm = row.get("EFFECTIVEYIELD")
        if ytm is None:
            ytm = row.get("YIELD")
        if ytm is None:
            continue
        spread_key = (float(ytm) - key_rate) * 100 if key_rate is not None else None
        spread_ruonia = (float(ytm) - ruonia) * 100 if ruonia is not None else None
        vol = row.get("VALTODAY") or 0
        out.append(
            {
                "SECID": row.get("SECID"),
                "SHORTNAME": row.get("SHORTNAME"),
                "issuer_key": rating.get("issuer_key"),
                "acra": rating.get("acra"),
                "expert_ra": rating.get("expert_ra"),
                "forecast": rating.get("forecast"),
                "EFFECTIVEYIELD": ytm,
                "DURATION": row.get("DURATION"),
                "AVG_VOLUME_20D_BLN": (vol / 1e9) if vol else None,
                "spread_key_bp": spread_key,
                "spread_ruonia_bp": spread_ruonia,
                "key_rate": key_rate,
                "ruonia_avg": ruonia,
                "NOTE": "снимок сборки" if not is_ofz else "ОФЗ-ПК · снимок сборки",
            }
        )
    out.sort(key=lambda r: (r.get("spread_key_bp") is None, -(r.get("spread_key_bp") or 0)))
    print(f"bondFloatersAaaSnapshot n={len(out)}")
    return out[:80]


if __name__ == "__main__":
    pack = build_bond_floaters_payload()
    print(
        f"bond_floaters ratings={pack['ratings_n']} "
        f"key_rate={pack['rates'].get('key_rate')} "
        f"ruonia={pack['rates'].get('ruonia_avg')}"
    )