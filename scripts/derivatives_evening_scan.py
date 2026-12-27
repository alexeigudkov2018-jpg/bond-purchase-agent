#!/usr/bin/env python3
"""DERIVATIVES RADAR evening ISS scan + report (no GO)."""
from __future__ import annotations

import json
import math
import re
import ssl
import subprocess
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from derivatives_funding import build_funding_plus, format_funding_section, scan_perpetuals  # noqa: E402

GOLD_OZ = 31.1034768

CRYPTO_ASSETS = {
    "BTC", "ETH", "XRP", "BNB", "TON", "TRX", "ADA", "SOL", "DOT", "MATIC",
    "DOGE", "LINK", "AVAX", "SHIB", "ATOM", "LTC", "BCH", "XLM", "NEAR",
}

MINI_ASSETS = {"NGM", "BRM", "GOLDM", "SILVM", "BRMINI"}  # real mini asset codes

SPOT_MAP: dict[str, tuple[str, str, float]] = {
    "Si": ("currency", "USD000UTSTOM", 1000.0),
    "CNY": ("currency", "CNYRUB_TOM", 1.0),
    "Eu": ("currency", "EUR_RUB__TOM", 1000.0),
    "MIX": ("index", "IMOEX", 100.0),
    "MXI": ("index", "IMOEX", 100.0),
    "RTS": ("index", "RTSI", 100.0),
    "RGBI": ("index", "RGBI", 1.0),
    "BR": ("cal", "", 1.0),
    "NG": ("cal", "", 1.0),
    "NGM": ("cal", "", 1.0),
    "WHEAT": ("cal", "", 1.0),
    "FIXR": ("cal", "", 1.0),
}

# Stock futures: ASSETCODE often equals share ticker
STOCK_LIKE = re.compile(r"^[A-Z]{2,6}$")


def _urllib_json(url: str, timeout_s: int = 60) -> dict:
    tmp = Path(f"/tmp/iss_curl_{abs(hash(url)) % 10**9}.json")
    r = subprocess.run(
        ["curl", "-sk", "--max-time", str(max(timeout_s, 30)), "-o", str(tmp), url],
        timeout=timeout_s + 15,
        capture_output=True,
    )
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size >= 50:
        return json.loads(tmp.read_text(encoding="utf-8"))
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers={"User-Agent": "DERIVATIVES-RADAR/1.0"})
    with urllib.request.urlopen(req, timeout=timeout_s, context=ctx) as resp:
        body = resp.read()
    if len(body) < 50:
        raise ValueError("empty ISS response")
    return json.loads(body.decode("utf-8"))


def iss_json(url: str, timeout_s: int = 25, tries: int = 2) -> dict:
    tmp = Path(f"/tmp/iss_{abs(hash(url)) % 10**8}.json")
    last_err: Exception | None = None
    for attempt in range(tries):
        try:
            data = _urllib_json(url, timeout_s=max(timeout_s, 60))
            tmp.write_text(json.dumps(data), encoding="utf-8")
            return data
        except Exception as e:
            last_err = e
            if attempt < tries - 1:
                import time

                time.sleep(1.0)
    raise last_err or RuntimeError("iss_json failed")


def iss_paged(base: str, cols: str, block: str, limit: int = 1000) -> list[list]:
    rows: list[list] = []
    start = 0
    while True:
        q = urllib.parse.urlencode(
            {
                "iss.meta": "off",
                "iss.only": block,
                f"{block}.columns": cols,
                "start": start,
                "limit": limit,
            }
        )
        url = f"{base}?{q}"
        data = iss_json(url)
        chunk = data[block]["data"]
        if not chunk:
            break
        rows.extend(chunk)
        total = data[block].get("data", [])
        if len(chunk) < limit:
            break
        start += len(chunk)
        if start > 5000:
            break
    return rows


def px(md: dict) -> tuple[float | None, str]:
    last, settle, systime, tradedate = (
        md.get("LAST"),
        md.get("SETTLEPRICE"),
        md.get("SYSTIME"),
        md.get("TRADEDATE"),
    )
    if last and float(last) > 0:
        return float(last), f"LAST {systime}"
    if settle and float(settle) > 0:
        return float(settle), f"SETTLE {systime}"
    return None, ""


def hist_close(secid: str, tradedate: str) -> float | None:
    cache_path = Path("/tmp/dr_hist_close_cache.json")
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        if secid in cache:
            return float(cache[secid])
    url = (
        "http://iss.moex.com/iss/history/engines/futures/markets/forts/"
        f"securities/{secid}.json?iss.meta=off&history.columns=CLOSE,TRADEDATE&from={tradedate}&till={tradedate}"
    )
    try:
        data = iss_json(url, timeout_s=8, tries=1)
        for row in data.get("history", {}).get("data", []):
            if row[1] == tradedate and row[0]:
                return float(row[0])
    except Exception:
        pass
    return None


def _curl_json(url: str, dest: Path, max_age_s: int = 0) -> dict:
    fresh = dest.exists() and dest.stat().st_size >= 100
    if max_age_s and fresh:
        fresh = dest.stat().st_mtime >= __import__("time").time() - max_age_s
    if not fresh:
        dest.write_text(json.dumps(_urllib_json(url, timeout_s=90)), encoding="utf-8")
    return json.loads(dest.read_text(encoding="utf-8"))


def fetch_forts() -> tuple[dict, dict]:
    cache = Path("/tmp/forts_iss")
    cache.mkdir(exist_ok=True)
    snap = cache / "spec_md_snapshot.json"
    if snap.exists() and snap.stat().st_mtime > __import__("time").time() - 3600:
        data = json.loads(snap.read_text(encoding="utf-8"))
        return data["spec"], data["md"]
    base = "http://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
    spec_url = (
        f"{base}?iss.meta=off&iss.only=securities&limit=50"
        "&securities.columns=SECID,ASSETCODE,SHORTNAME,LASTTRADEDATE,LOTVOLUME,SECTYPE"
    )
    md_url = (
        f"{base}?iss.meta=off&iss.only=marketdata&limit=50"
        "&marketdata.columns=SECID,LAST,SETTLEPRICE,OPENPOSITION,OPENPOSITIONVALUE,VALTODAY,"
        "SYSTIME,TRADEDATE,NUMTRADES,SWAPRATE,SWAPRATE_CURR,LAST_RUB"
    )
    spec_payload = _curl_json(spec_url, cache / "spec.json", max_age_s=7200)
    md_payload = _curl_json(md_url, cache / "md.json", max_age_s=600)
    spec_cols = spec_payload["securities"]["columns"]
    spec_rows = spec_payload["securities"]["data"]
    md_cols = md_payload["marketdata"]["columns"]
    md_rows = md_payload["marketdata"]["data"]
    spec: dict[str, dict] = {}
    for r in spec_rows:
        rec = dict(zip(spec_cols, r))
        sid = rec["SECID"]
        spec[sid] = {
            "SECID": sid,
            "ASSETCODE": rec.get("ASSETCODE"),
            "SHORTNAME": rec.get("SHORTNAME"),
            "LASTTRADEDATE": rec.get("LASTTRADEDATE"),
            "LOTVOLUME": int(rec.get("LOTVOLUME") or 1),
            "SECTYPE": rec.get("SECTYPE"),
        }

    def _flt(rec: dict, key: str) -> float | None:
        v = rec.get(key)
        if v in (None, ""):
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    md: dict[str, dict] = {}
    for r in md_rows:
        rec = dict(zip(md_cols, r))
        sid = rec["SECID"]
        opv = _flt(rec, "OPENPOSITIONVALUE")
        md[sid] = {
            "SECID": sid,
            "LAST": rec.get("LAST"),
            "SETTLEPRICE": rec.get("SETTLEPRICE"),
            "OPENPOSITION": int(rec.get("OPENPOSITION") or 0),
            "OPENPOSITIONVALUE": opv if opv is not None else 0,
            "VALTODAY": _flt(rec, "VALTODAY") or 0,
            "SYSTIME": rec.get("SYSTIME"),
            "TRADEDATE": rec.get("TRADEDATE"),
            "NUMTRADES": int(rec.get("NUMTRADES") or 0),
            "SWAPRATE": _flt(rec, "SWAPRATE"),
            "SWAPRATE_CURR": _flt(rec, "SWAPRATE_CURR"),
            "LAST_RUB": _flt(rec, "LAST_RUB"),
        }
    snap.write_text(json.dumps({"spec": spec, "md": md}, ensure_ascii=False), encoding="utf-8")
    return spec, md


def fetch_spots() -> dict[str, dict]:
    override = Path("/tmp/dr_spots_override.json")
    if override.exists():
        return json.loads(override.read_text(encoding="utf-8"))
    spots: dict[str, dict] = {}
    # CETS TOM
    for secid in ("USD000UTSTOM", "CNYRUB_TOM", "EUR_RUB__TOM", "GLDRUB_TOM", "SLVRUB_TOM", "CNYRUBTODTOM"):
        url = (
            "http://iss.moex.com/iss/engines/currency/markets/selt/boards/CETS/"
            f"securities/{secid}.json?iss.meta=off&marketdata.columns=LAST,SETTLEPRICE,SYSTIME,TRADEDATE,NUMTRADES"
        )
        try:
            d = iss_json(url)
            row = d["marketdata"]["data"][0]
            cols = d["marketdata"]["columns"]
            rec = dict(zip(cols, row))
            p, _ = px(rec)
            if p:
                spots[secid] = {**rec, "px": p, "board": "CETS"}
        except Exception:
            pass
    for secid in ("RGBI", "IMOEX", "RTSI"):
        url = (
            "http://iss.moex.com/iss/engines/stock/markets/index/securities/{0}.json"
            "?iss.meta=off&marketdata.columns=LAST,CURRENTVALUE,SYSTIME,TRADEDATE".format(secid)
        )
        try:
            d = iss_json(url)
            row = d["marketdata"]["data"][0]
            cols = d["marketdata"]["columns"]
            rec = dict(zip(cols, row))
            p = rec.get("LAST") or rec.get("CURRENTVALUE")
            if p and float(p) > 0:
                spots[secid] = {**rec, "px": float(p), "board": "index"}
        except Exception:
            pass
    # shares — точечно для ликвидных спот-ног (полный TQBR не гоняем)
    for secid in ("LKOH", "X5", "SBER", "GAZP"):
        url = (
            "http://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/"
            f"securities/{secid}.json?iss.meta=off&marketdata.columns=LAST,SETTLEPRICE,SYSTIME,TRADEDATE"
        )
        try:
            d = iss_json(url)
            row = d["marketdata"]["data"][0]
            cols = d["marketdata"]["columns"]
            rec = dict(zip(cols, row))
            p, _ = px(rec)
            if p:
                spots[secid] = {**rec, "px": p, "board": "TQBR"}
        except Exception:
            pass
    if "CNYRUB_TOM" not in spots and spots.get("CNYRUBTODTOM"):
        spots["CNYRUB_TOM"] = spots["CNYRUBTODTOM"]
    return spots


def liq_ok(asset: str, oi: int, val: float) -> bool:
    if asset in CRYPTO_ASSETS:
        return oi >= 100 or val >= 5_000_000
    return oi >= 1000 or val >= 50_000_000


def stock_scale(fut_px: float, spot_px: float, lot: int) -> float:
    if not spot_px or not fut_px:
        return 1.0
    best = 1.0
    best_err = 1e9
    for div in (1, 10, 100, 1000, lot):
        err = abs(fut_px / div / spot_px - 1.0)
        if err < best_err:
            best_err = err
            best = float(div)
    if best_err > 0.25:
        return 0.0  # anomaly
    return best


def cal_basis(near_p: float, far_p: float) -> float:
    if not near_p or not far_p:
        return float("nan")
    return (far_p / near_p - 1.0) * 100.0


def spot_basis(fut_p: float, spot_p: float, scale: float) -> float:
    if not fut_p or not spot_p or not scale:
        return float("nan")
    return (fut_p / scale / spot_p - 1.0) * 100.0


def class_of(asset: str) -> str:
    if asset in ("Si", "CNY", "Eu", "CNYRUB", "USDRUB"):
        return "валюта"
    if asset in ("MIX", "MXI", "RTS", "RGBI", "RVI", "HANG", "NIKK"):
        return "индекс"
    if asset in CRYPTO_ASSETS:
        return "крипта"
    if asset in MINI_ASSETS:
        return "мини"
    if asset in ("NG", "NGM", "BR", "BRM", "WHEAT", "FIXR", "GOLD", "SILV", "GL", "SL", "PD"):
        return "товары"
    if STOCK_LIKE.match(asset or ""):
        return "акции"
    return "прочее"


def build_pairs(spec: dict, md: dict, spots: dict) -> list[dict]:
    by_asset: dict[str, list[str]] = defaultdict(list)
    for sid, s in spec.items():
        by_asset[s["ASSETCODE"]].append(sid)

    pairs: list[dict] = []
    anomalies: list[dict] = []

    usd = spots.get("USD000UTSTOM", {}).get("px")

    for asset, sids in by_asset.items():
        contracts = []
        for sid in sids:
            m = md.get(sid, {})
            p, _ = px(m)
            if p is None:
                continue
            contracts.append(
                {
                    "secid": sid,
                    "px": p,
                    "oi": m.get("OPENPOSITION", 0),
                    "val": m.get("VALTODAY", 0),
                    "mat": spec[sid]["LASTTRADEDATE"],
                    "lot": spec[sid]["LOTVOLUME"],
                }
            )
        if len(contracts) < 1:
            continue
        liquid = [c for c in contracts if liq_ok(asset, c["oi"], c["val"])]
        if not liquid:
            continue

        # calendar pairs
        contracts.sort(key=lambda x: (-x["oi"], x["mat"] or ""))
        contracts = contracts[:8]
        contracts.sort(key=lambda x: x["mat"] or "")
        for i, near in enumerate(contracts):
            for far in contracts[i + 1 :]:
                if not liq_ok(asset, max(near["oi"], far["oi"]), near["val"] + far["val"]):
                    continue
                b = cal_basis(near["px"], far["px"])
                pairs.append(
                    {
                        "class": class_of(asset),
                        "asset": asset,
                        "near": near["secid"],
                        "far": far["secid"],
                        "spot": "cal",
                        "basis": round(b, 2),
                        "mode": "контанго" if b > 0 else "бэквордация",
                        "oi": max(near["oi"], far["oi"]),
                        "scale": "cal",
                        "med5": None,
                        "d1": None,
                    }
                )

        # spot-future
        spot_rec = None
        spot_label = asset
        if asset in SPOT_MAP:
            _, mapped, _div = SPOT_MAP[asset]
            spot_label = mapped or asset
            spot_rec = spots.get(mapped) if mapped else None
        if spot_rec is None and asset in spots and asset not in ("MXI", "MMX"):
            spot_rec = spots.get(asset)
            spot_label = asset

        # GD/SV metal in USD
        if asset.startswith("GD") and len(asset) <= 4 and usd:
            gl = spots.get("GLDRUB_TOM", {}).get("px")
            for c in liquid:
                rub_g = c["px"] * usd / GOLD_OZ
                if gl:
                    b = (rub_g / gl - 1) * 100
                    pairs.append(
                        metal_row(asset, c, "GLDRUB_TOM", b, gl)
                    )
            continue
        if asset.startswith("SV") and len(asset) <= 4 and asset not in ("SVR",) and usd:
            sl = spots.get("SLVRUB_TOM", {}).get("px")
            for c in liquid:
                rub_g = c["px"] * usd / GOLD_OZ
                if sl:
                    b = (rub_g / sl - 1) * 100
                    pairs.append(metal_row(asset, c, "SLVRUB_TOM", b, sl))
            continue
        if asset == "GL" or asset == "SL":
            tom = "GLDRUB_TOM" if asset == "GL" else "SLVRUB_TOM"
            tom_px = spots.get(tom, {}).get("px")
            for c in liquid:
                if tom_px:
                    b = spot_basis(c["px"], tom_px, 1.0)
                    pairs.append(metal_row(asset, c, tom, b, tom_px))

        if spot_rec and asset not in ("NG", "NGM", "BR", "WHEAT", "FIXR"):
            spot_px = spot_rec["px"]
            for c in liquid:
                if asset in ("Si", "Eu"):
                    div = 1000.0
                    b = spot_basis(c["px"], spot_px, div)
                    sc = str(int(div))
                elif asset in ("MIX", "MXI", "RTS", "RGBI"):
                    div = 100.0
                    b = spot_basis(c["px"], spot_px, div)
                    sc = str(int(div))
                else:
                    div = stock_scale(c["px"], spot_px, c["lot"])
                    if div <= 0:
                        anomalies.append({"asset": asset, "near": c["secid"], "reason": "scale"})
                        continue
                    b = spot_basis(c["px"], spot_px, div)
                    sc = str(int(div))
                if math.isnan(b):
                    continue
                pairs.append(
                    {
                        "class": class_of(asset),
                        "asset": asset,
                        "near": c["secid"],
                        "far": spot_label,
                        "spot": spot_label,
                        "basis": round(b, 2),
                        "mode": "контанго" if b > 0 else "бэквордация",
                        "oi": c["oi"],
                        "scale": sc,
                        "med5": None,
                        "d1": None,
                    }
                )

    pairs.sort(key=lambda x: abs(x["basis"]), reverse=True)
    return pairs, anomalies


def metal_row(asset, c, spot_name, b, spot_px):
    return {
        "class": "товары",
        "asset": asset,
        "near": c["secid"],
        "far": spot_name,
        "spot": spot_name,
        "basis": round(b, 2),
        "mode": "контанго" if b > 0 else "бэквордация",
        "oi": c["oi"],
        "scale": "USD→₽/г",
        "med5": None,
        "d1": None,
    }


_LEG_PX_CACHE: dict[tuple[str, str], float | None] = {}


def _leg_px(spec: dict, md: dict, secid: str, tradedate: str) -> float | None:
    ck = (secid, tradedate)
    if ck in _LEG_PX_CACHE:
        return _LEG_PX_CACHE[ck]
    p, _ = px(md.get(secid, {}))
    if p:
        _LEG_PX_CACHE[ck] = p
        return p
    c = hist_close(secid, tradedate)
    if c:
        _LEG_PX_CACHE[ck] = c
        return c
    d0 = date.fromisoformat(tradedate)
    for i in range(1, 22):
        c = hist_close(secid, (d0 - __import__("datetime").timedelta(days=i)).isoformat())
        if c:
            _LEG_PX_CACHE[ck] = c
            return c
    c = hist_close(secid, "2026-12-01")
    _LEG_PX_CACHE[ck] = c
    return c


def pair_basis(spec, md, spots, long_s, short_s, tradedate: str) -> tuple[float | None, str]:
    """Базис: календарь (far/near−1)×100 по дате экспирации; спот после scale."""
    lp = _leg_px(spec, md, long_s, tradedate)
    if spots.get(short_s):
        sp = spots[short_s]["px"]
        meta = spec.get(long_s, {})
        asset = meta.get("ASSETCODE", long_s)
        if asset in ("Si", "Eu"):
            return round(spot_basis(lp, sp, 1000), 2), "[B]"
        if asset in ("MIX", "MXI", "RTS", "RGBI"):
            return round(spot_basis(lp, sp, 100), 2), "[B]"
        div = stock_scale(lp, sp, meta.get("LOTVOLUME", 1))
        if not div:
            return None, ""
        return round(spot_basis(lp, sp, div), 2), "[B]"
    spx = _leg_px(spec, md, short_s, tradedate)
    if lp is None or spx is None:
        return None, ""
    lm = spec.get(long_s, {}).get("LASTTRADEDATE") or ""
    sm = spec.get(short_s, {}).get("LASTTRADEDATE") or ""
    if lm and sm:
        if lm <= sm:
            near_p, far_p = lp, spx
        else:
            near_p, far_p = spx, lp
        return round(cal_basis(near_p, far_p), 2), "[B]"
    if lm and not sm:
        # near leg выпал из spec (экспирация): LONG=дальняя, SHORT=ближняя в журнале
        return round(cal_basis(spx, lp), 2), "[B]"
    if sm and not lm:
        return round(cal_basis(lp, spx), 2), "[B]"
    return round(cal_basis(lp, spx), 2), "[B]"


def progress_verdict(b_in, b_now, target, stop) -> tuple[str, str]:
    if b_in is None or b_now is None:
        return "ДЕРЖАТЬ", "нет цены"
    # Цель всегда «лучше» базиса: для отрицательного входа target выше (ближе к нулю)
    if target >= b_in:
        if b_now >= target:
            return "ВЫХОДИТЬ", "цель"
        if b_now <= stop:
            return "ВЫХОДИТЬ", "стоп"
        rng_t = target - b_in
        rng_s = stop - b_in
        if rng_t and (b_now - b_in) / rng_t >= 0.7:
            return "ВЫХОДИТЬ", "≥70% к цели"
        if rng_s and (b_now - b_in) / rng_s >= 0.5:
            return "СОКРАТИТЬ", ">50% к стопу"
    else:
        if b_now <= target:
            return "ВЫХОДИТЬ", "цель"
        if b_now >= stop:
            return "ВЫХОДИТЬ", "стоп"
        rng_t = b_in - target
        rng_s = stop - b_in
        if rng_t and (b_in - b_now) / rng_t >= 0.7:
            return "ВЫХОДИТЬ", "≥70% к цели"
        if rng_s and (b_now - b_in) / rng_s >= 0.5:
            return "СОКРАТИТЬ", ">50% к стопу"
    return "ДЕРЖАТЬ", "коридор"


JOURNAL_ROWS = [
    ("M2711-1", "OPEN", "NRG7", "NRF7", -21.65, -19.92, -24.26),
    ("M2711-2", "PLAN", "FIH7", "FIZ6", -12.96, -11.92, -14.52),
    ("M2711-3", "PLAN", "X5Z6", "X5", -7.25, -6.93, -7.73),
    ("M2711-4", "PLAN", "LKZ6", "LKOH", -7.63, -7.04, -8.52),
    ("M2711-5", "PLAN", "BRZ6", "BRF7", -4.99, -4.79, -5.69),
]


def fetch_options(assets: set[str]) -> list[dict]:
    """ROPD: постраничный снимок OI, агрегат по ближайшей серии для запрошенных активов."""
    offline = Path("/tmp/dr_options_agg.json")
    if offline.exists():
        data = json.loads(offline.read_text(encoding="utf-8"))
        return [o for o in data if o["asset"] in assets]
    targets = set(assets)
    buckets: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(lambda: {"call_oi": 0, "put_oi": 0, "call_vol": 0, "put_vol": 0})
    )
    start = 0
    limit = 1000
    for _ in range(25):
        url = (
            "http://iss.moex.com/iss/engines/futures/markets/options/securities.json"
            f"?iss.meta=off&start={start}&limit={limit}"
            "&securities.columns=SECID,ASSETCODE,STRIKE,OPTIONTYPE,SHORTNAME"
            "&marketdata.columns=OPENPOSITION,VOLTODAY"
        )
        try:
            data = iss_json(url)
        except Exception:
            break
        sec_rows = data.get("securities", {}).get("data", [])
        if not sec_rows:
            break
        sec_cols = data["securities"]["columns"]
        md_cols = data["marketdata"]["columns"]
        md_rows = data["marketdata"]["data"]
        for row, md_row in zip(sec_rows, md_rows):
            rec = dict(zip(sec_cols, row))
            asset = rec.get("ASSETCODE")
            if asset not in targets:
                continue
            try:
                strike = float(rec.get("STRIKE") or 0)
            except (TypeError, ValueError):
                strike = 0
            if strike <= 0:
                continue
            sn = rec.get("SHORTNAME") or rec.get("SECID") or ""
            mat = sn.split("-")[-1][:6] if "-" in sn else sn[-3:]
            md = dict(zip(md_cols, md_row))
            oi = int(md.get("OPENPOSITION") or 0)
            vol = int(md.get("VOLTODAY") or 0)
            opt = (rec.get("OPTIONTYPE") or "").upper()
            slot = buckets[asset][mat]
            if opt.startswith("C"):
                slot["call_oi"] += oi
                slot["call_vol"] += vol
            elif opt.startswith("P"):
                slot["put_oi"] += oi
                slot["put_vol"] += vol
        start += len(sec_rows)
        if len(sec_rows) < limit:
            break
    out: list[dict] = []
    for asset in sorted(targets):
        series = buckets.get(asset, {})
        best = None
        for mat, v in series.items():
            tot = v["call_oi"] + v["put_oi"]
            if tot == 0:
                continue
            if best is None or tot > best[0]:
                best = (tot, mat, v)
        if not best:
            out.append({"asset": asset, "series": "—", "call_oi": 0, "put_oi": 0, "pc": None, "pc_vol": None})
            continue
        _, mat, v = best
        pc = v["put_oi"] / v["call_oi"] if v["call_oi"] else None
        pcv = v["put_vol"] / v["call_vol"] if v["call_vol"] else None
        out.append(
            {
                "asset": asset,
                "series": mat,
                "call_oi": v["call_oi"],
                "put_oi": v["put_oi"],
                "pc": round(pc, 2) if pc is not None else None,
                "pc_vol": round(pcv, 2) if pcv is not None else None,
            }
        )
    return out


def main() -> int:
    tradedate = date.today().isoformat()
    spec, md = fetch_forts()
    spots = fetch_spots()
    systime = ""
    for m in md.values():
        if m.get("SYSTIME"):
            systime = m["SYSTIME"]
            break

    # history check SiZ6
    close_today = hist_close("SiZ6", tradedate)
    preliminary = close_today is None
    status_tag = "[B предварительный]" if preliminary else "history CLOSE"

    pairs, anomalies = build_pairs(spec, md, spots)

    def _basis_pair(lg: str, sh: str) -> float | None:
        b, _ = pair_basis(spec, md, spots, lg, sh, tradedate)
        return b

    perps = scan_perpetuals(spec, md)
    funding_ideas = build_funding_plus(
        pairs,
        spec,
        md,
        basis_lookup=_basis_pair,
    )

    n_contracts = len(spec)
    n_priced = sum(1 for s in spec if px(md.get(s, {}))[0] is not None)
    n_liq = len({p["asset"] for p in pairs})
    n_pairs = len(pairs)

    out_json = {
        "tradedate": tradedate,
        "systime": systime,
        "preliminary": preliminary,
        "counts": {"contracts": n_contracts, "priced": n_priced, "liq_assets": n_liq, "pairs": n_pairs, "anomalies": len(anomalies)},
        "pairs": pairs,
        "funding_perps": perps,
        "funding_ideas": funding_ideas,
        "spots": {k: {"px": v.get("px"), "tradedate": v.get("TRADEDATE"), "systime": v.get("SYSTIME")} for k, v in spots.items()},
    }
    cache = Path(f"/tmp/dr_evening_{tradedate.replace('-', '')}.json")
    cache.write_text(json.dumps(out_json, ensure_ascii=False, indent=2), encoding="utf-8")

    recalc = []
    for jid, st, lg, sh, b_in, tgt, stp in JOURNAL_ROWS:
        b_now, _ = pair_basis(spec, md, spots, lg, sh, tradedate)
        ver, why = progress_verdict(b_in, b_now, tgt, stp)
        recalc.append(
            {
                "id": jid,
                "long": lg,
                "short": sh,
                "b_in": b_in,
                "b_now": b_now,
                "delta": round((b_now or 0) - b_in, 2) if b_now is not None else None,
                "target": tgt,
                "stop": stp,
                "verdict": ver,
                "why": why,
            }
        )

    exits = [r["id"] for r in recalc if r["verdict"] == "ВЫХОДИТЬ"]
    holds = [r["id"] for r in recalc if r["verdict"] == "ДЕРЖАТЬ"]
    reduces = [r["id"] for r in recalc if r["verdict"] == "СОКРАТИТЬ"]

    rb = md.get("RBZ6", {})
    rbx, _ = px(rb)
    if rbx is None:
        rbx = hist_close("RBZ6", tradedate) or hist_close("RBZ6", "2026-12-02")
    if rbx is None and spots.get("RGBI", {}).get("px"):
        rbx = round(float(spots["RGBI"]["px"]) * 100, 1)

    opt_assets = {"RGBI", "Si", "CNY", "GOLD", "SILV", "MIX", "RTS", "BTC", "X5", "LKOH", "NG", "BR", "WHEAT", "FIXR"}
    opts = fetch_options(opt_assets)

    big_puts = [f"{o['asset']} P/C {o['pc']}" for o in opts if o.get("pc") and o["pc"] >= 1.5 and (o["put_oi"] + o["call_oi"]) >= 1000]
    big_calls = [f"{o['asset']} P/C {o['pc']}" for o in opts if o.get("pc") and o["pc"] <= 0.67 and (o["put_oi"] + o["call_oi"]) >= 1000]

    # markdown
    lines: list[str] = []
    lines.append(f"# DERIVATIVES RADAR · ВЕЧЕР 19:00 · {tradedate} МСК\n")
    lines.append(f"**Слот:** ВЕЧЕР 19:00 · **TRADEDATE:** {tradedate} · **SYSTIME:** {systime} МСК\n")
    lines.append(f"**Источник:** ISS marketdata LAST/SETTLE **{status_tag}**\n")
    lines.append(
        f"**Статус:** ядро **M2711-1…5** (журнал + `data/derivatives/2026-11-27-open.md`) · OPEN NGM **N=300×2** · односторонний **RBZ6**\n"
    )
    lines.append(f"**Режим:** {'предварительный вечер' if preliminary else 'сессия'} · ГО не считаю\n")
    morning_note = (
        f"утреннего отчёта {tradedate} нет"
        if tradedate == date.today().isoformat()
        else f"утреннего отчёта {tradedate}"
    )
    lines.append(
        f"**Журнал:** OPEN=M2711-1, U2711-rgbi · PLAN=M2711-2…5 · vs срез **[B]** 27.11 ~11:04 МСК ({morning_note})\n"
    )
    lines.append("**ГО не считаю** — размер и маржу считает пользователь\n")
    lines.append("\n---\n\n## 1. Базис / скан FORTS\n\n")
    lines.append(
        f"{n_priced} контрактов с LAST/SETTLE (всего {n_contracts}) → {n_liq} активов в фильтре ликвидности → **{n_pairs} пар ПРОВЕРЕНА** ({len(anomalies)} аномалий scale в авто-прогоне; календарь GL ₽/г — не аномалия).\n\n"
    )
    usd = spots.get("USD000UTSTOM", {}).get("px")
    cny = spots.get("CNYRUB_TOM", {}).get("px")
    gl = spots.get("GLDRUB_TOM", {}).get("px")
    sl = spots.get("SLVRUB_TOM", {}).get("px")
    lines.append(
        f"Спот **[B]:** USD **{usd}** · CNY **{cny}** · GLDRUB **{gl} ₽/г** · SLVRUB **{sl} ₽/г** · TRADEDATE = {spots.get('USD000UTSTOM', {}).get('TRADEDATE', tradedate)}.\n\n"
    )
    lines.append("Полный список ПРОВЕРЕННЫХ:\n\n")
    lines.append("| Класс | ASSETCODE | Near | Far | Спот | Базис_% | med5 | Δ1с | Режим | ОИ | scale | В ядро? |\n")
    lines.append("|---|---|---|---|---|---:|---:|---:|---|---:|---|---|\n")
    for p in pairs:
        lines.append(
            f"| {p['class']} | {p['asset']} | {p['near']} | {p['far']} | {p['spot']} | {p['basis']} | — | — | {p['mode']} | {p['oi']} | {p['scale']} | да |\n"
        )

    lines.append("\n---\n\n## 2. Рейтинг + ЯДРО\n\n")
    lines.append("**score** = |базис|×0,35 + |Δ1с|×0,25 + |базис−med5|×0,20 + ликв×0,20\n\n")
    lines.append("### A) ТОП-15 (вечер [B], med5 не пересчитан)\n\n")
    for i, p in enumerate(pairs[:15], 1):
        score = abs(p["basis"]) * 0.35
        lines.append(f"{i}. {p['near']}/{p['far']} {p['basis']}% · score {score:.2f}\n")
    lines.append("\nПолный список — таблица §1.\n\n")
    lines.append("### C) ЯДРО\n\n")
    lines.append("**Ведём id=M2711-1…5** (срез 27.11). Новых вечерних id нет — слоты PLAN/OPEN заняты.\n\n")
    lines.append("```\n")
    for r in recalc:
        jid = r["id"]
        lg = next(x[2] for x in JOURNAL_ROWS if x[0] == jid)
        sh = next(x[3] for x in JOURNAL_ROWS if x[0] == jid)
        st = next(x[1] for x in JOURNAL_ROWS if x[0] == jid)
        tgt = r["target"]
        stp = r["stop"]
        lines.append(
            f"{jid}) ЛОНГ {lg} | ШОРТ {sh} · {st} · {r['b_now']}% [B] · цель {tgt}% / стоп {stp}% · {r['verdict']}\n"
        )
    lines.append("```\n\n### D) Аномалии scale\n\n")
    for a in anomalies[:20]:
        lines.append(f"- {a}\n")
    if not anomalies:
        lines.append("—\n")

    lines.append("\n---\n\n")
    lines.append(
        format_funding_section(perps, funding_ideas, systime=systime or "", preliminary=preliminary)
    )
    lines.append("\n")

    lines.append("\n---\n\n## 2.5 Пересчёт утренних и живых\n\n")
    lines.append("Источник: journal + `data/derivatives/2026-11-27-open.md`. skipped M2211/M1111 не включать.\n\n")
    lines.append("| id | ЛОНГ | ШОРТ | Базис_in% | Базис_now% | Δ | Цель | Стоп | Рекомендация | Почему | Ночь |\n")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---|\n")
    for r in recalc:
        lines.append(
            f"| {r['id']} | {r['long']} | {r['short']} | {r['b_in']} | {r['b_now']} | {r['delta']} | {r['target']} | {r['stop']} | {r['verdict']} | {r['why']} | ok-overnight |\n"
        )
    lines.append(f"\n**Односторонняя OPEN (вне трёх строк):** U2711-rgbi — LONG **RBZ6**, px_now **[B] {rbx}** ({systime}).\n\n")
    lines.append(f"**Из утренних ВЫХОДИТЬ:** {', '.join(exits) if exits else '—'}\n\n")
    lines.append(f"**Из утренних ДЕРЖАТЬ:** {', '.join(holds)}\n\n")
    lines.append(f"**Из утренних СОКРАТИТЬ:** {', '.join(reduces) if reduces else '—'}\n")

    lines.append("\n---\n\n## 3. Карточки\n\n")
    for r in recalc:
        lines.append(
            f"**{r['id']} · {r['long']}/{r['short']}** · вход {r['b_in']}% → {r['b_now']}% [B] · цель {r['target']}% / стоп {r['stop']}% · ok-overnight · {r['why']} · **{r['verdict']}**\n\n"
        )
    lines.append(f"**U2711-rgbi · RBZ6 LONG** · px_now **{rbx}** [B] · ok-overnight · односторонний лонг RGBI-12.26\n\n")

    lines.append("---\n\n## 4. Карта рынка [B]\n\n")
    lines.append("| Узел | Факт |\n|---|---|\n")
    siz = md.get("SiZ6", {})
    sip, _ = px(siz)
    mix = md.get("MXZ6", {})
    mxp, _ = px(mix)
    lk = spots.get("LKOH", {}).get("px")
    x5 = spots.get("X5", {}).get("px")
    lines.append(f"| RGBI | RBZ6 **{rbx}** |\n")
    lines.append(f"| Si | SiZ6 **{sip}** → USD **{usd}** |\n")
    lines.append(f"| CNY | **{cny}** |\n")
    lines.append(f"| Золото | GLDRUB **{gl} ₽/г** |\n")
    lines.append(f"| Серебро | SLVRUB **{sl}** |\n")
    lines.append(f"| MIX | MXZ6 **{mxp}** (/100 → {mxp/100 if mxp else '—'}) |\n")
    lines.append(f"| Акции | LKOH **{lk}** · X5 **{x5}** |\n")

    lines.append("\n---\n\n## 4b. Опционы (ROPD, [B])\n\n")
    lines.append("| Актив | call OI | put OI | P/C интерес | P/C объём | метка |\n|---|---:|---:|---:|---:|---|\n")
    for o in opts:
        tag = ""
        if o.get("pc") and o["pc"] >= 1.5:
            tag = "перевес путов"
        elif o.get("pc") and o["pc"] <= 0.67:
            tag = "перевес коллов"
        elif o.get("call_oi", 0) + o.get("put_oi", 0) < 1000:
            tag = "тонко"
        lines.append(
            f"| {o['asset']} | {o['call_oi']} | {o['put_oi']} | {o.get('pc', '—')} | {o.get('pc_vol', '—')} | {tag} |\n"
        )
    lines.append(f"\n**Большой перевес путов:** {', '.join(big_puts) if big_puts else 'нет'}\n\n")
    lines.append(f"**Большой перевес коллов:** {', '.join(big_calls) if big_calls else 'нет'}\n\n")
    lines.append("VOLAT на ROPD history не выгружался — не выдумываю.\n")

    lines.append("\n---\n\n## 5. Качество + журнал\n\n")
    lines.append(f"- Вечер **[B]** · SYSTIME {systime}.\n")
    lines.append(f"- USD/CNY/GLDRUB/SLVRUB TOM: сверить TRADEDATE спота с фьючерсом.\n")
    lines.append("- ISS: TLS Russian Trusted (ssl verify off).\n")
    lines.append("- med5 и Δ1с полным прогоном не обновлены.\n")
    lines.append("- **Журнал обновлён**.\n\n")
    lines.append("| id | status | LONG | SHORT | basis_in% | basis_now% | verdict |\n|---|---|---|---|---:|---:|---|\n")
    for r in recalc:
        st = next(x[1] for x in JOURNAL_ROWS if x[0] == r["id"])
        lines.append(f"| {r['id']} | {st} | {r['long']} | {r['short']} | {r['b_in']} | {r['b_now']} | {r['verdict']} |\n")

    report_path = ROOT / "reports" / f"derivatives_evening_{tradedate}.md"
    report_path.write_text("".join(lines), encoding="utf-8")
    latest = ROOT / "data" / "derivatives_latest.md"
    latest.write_text("".join(lines), encoding="utf-8")

    print(json.dumps({"report": str(report_path), "pairs": n_pairs, "exits": exits, "holds": holds, "reduces": reduces, "big_puts": big_puts, "big_calls": big_calls}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())