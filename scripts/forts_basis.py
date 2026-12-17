"""Базис FORTS · вменённая ставка · фандинг вечных (макро + акции).

Soft-fail по контрактам: сбой одного SECID не валит payload.
Источник: MOEX ISS engines/futures/markets/forts + споты TQBR/CETS/index.
"""
from __future__ import annotations

import csv
import json
import math
import subprocess
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

GOLD_OZ = 31.1034768

# Терминал — акции, для которых ищем вечный *F
EQUITY_UNIVERSE = (
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "OZON", "HEAD", "RUAL", "MTSS", "RTKM", "RTKMP", "IRAO", "HYDR", "FEES", "RASP",
    "MTLR", "AFLT", "PIKK", "SMLT", "LSRG", "PHOR", "AKRN", "FLOT", "NMTP", "TRNFP",
    "BANEP", "BANE", "SIBN", "POSI", "ASTR", "DIAS", "SOFL", "VKCO", "MVID", "LENT",
    "FIVE", "MGNT", "BELU", "ENPG", "UPRO", "OGKB", "TGKA", "MSNG",
)

EQUITY_ALIASES = {"FIVE": "X5", "SURG": "SNGS", "X5": "FIVE", "SNGS": "SURG"}

# Макро: id → (title, spot_kind, spot_secid, perp_secid, asset_code, multiplier)
# multiplier: futures_px / multiplier ≈ spot units (MIX×100, Si×1000, CNY×1)
MACRO_SPECS = (
    {
        "id": "imoex",
        "title": "Индекс IMOEX",
        "spot_kind": "index",
        "spot_secid": "IMOEX",
        "perp_secid": "IMOEXF",
        "asset": "MIX",
        "mult": 100.0,
    },
    {
        "id": "cny",
        "title": "Юань CNY",
        "spot_kind": "cets",
        "spot_secid": "CNYRUB_TOM",
        "perp_secid": "CNYRUBF",
        "asset": "CNY",
        "mult": 1.0,
    },
    {
        "id": "usd",
        "title": "Доллар USD",
        "spot_kind": "cets",
        "spot_secid": "USD000UTSTOM",
        "perp_secid": "USDRUBF",
        "asset": "Si",
        "mult": 1000.0,
    },
    {
        "id": "gold",
        "title": "Золото",
        "spot_kind": "cets",
        "spot_secid": "GLDRUB_TOM",
        "perp_secid": "GLDRUBF",
        "asset": "GOLD",
        "mult": None,  # special: USD/oz → RUB/g
    },
)

THRESH_BASIS_HOT = 0.35  # % — сильный перекос для вечных
THRESH_BASIS_MILD = 0.12
THRESH_SPREAD_HOT = 3.0  # п.п. к RUSFAR


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x) or x == 0:
        return None
    return x


def _iss_json(url: str, timeout_s: int = 45, attempts: int = 3) -> dict[str, Any]:
    tmp = Path(f"/tmp/forts_basis_{abs(hash(url)) % 10**9}.json")
    last_err: Exception | None = None
    for i in range(max(1, attempts)):
        try:
            subprocess.run(
                ["curl", "-sk", "--max-time", str(timeout_s), "-o", str(tmp), url],
                check=True,
                timeout=timeout_s + 20,
            )
            if tmp.stat().st_size < 40:
                raise ValueError("empty ISS response")
            return json.loads(tmp.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if i + 1 < attempts:
                import time

                time.sleep(0.8 * (i + 1))
    raise last_err or RuntimeError("ISS fetch failed")


def load_cached_payload() -> dict[str, Any] | None:
    path = DERIVED / "forts_basis.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _table(data: dict[str, Any], block: str) -> list[dict[str, Any]]:
    blk = data.get(block) or {}
    cols = blk.get("columns") or []
    rows = []
    for row in blk.get("data") or []:
        rows.append({cols[i]: row[i] if i < len(row) else None for i in range(len(cols))})
    return rows


def fetch_forts_snapshot() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    base = "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
    q = urllib.parse.urlencode(
        {
            "iss.meta": "off",
            "iss.only": "securities,marketdata",
            "securities.columns": "SECID,SHORTNAME,ASSETCODE,LASTTRADEDATE,LASTDELDATE,SECTYPE",
            "marketdata.columns": "SECID,LAST,SETTLEPRICE,PREVSETTLEPRICE,NUMTRADES,VOLTODAY,OPENPOSITION",
        }
    )
    data = _iss_json(f"{base}?{q}")
    return _table(data, "securities"), _table(data, "marketdata")


def _px_md(row: dict[str, Any] | None) -> tuple[float | None, str]:
    if not row:
        return None, ""
    for key in ("LAST", "SETTLEPRICE", "PREVSETTLEPRICE"):
        v = _num(row.get(key))
        if v is not None and v > 0:
            return v, key
    return None, ""


def fetch_spot_index(secid: str) -> tuple[float | None, str]:
    url = (
        "https://iss.moex.com/iss/engines/stock/markets/index/securities/"
        f"{secid}.json?iss.meta=off&iss.only=marketdata"
        "&marketdata.columns=CURRENTVALUE,LASTVALUE,LASTCLOSEVALUE"
    )
    try:
        rows = _table(_iss_json(url), "marketdata")
        if not rows:
            return None, ""
        r = rows[0]
        for key in ("CURRENTVALUE", "LASTVALUE", "LASTCLOSEVALUE"):
            v = _num(r.get(key))
            if v is not None and v > 0:
                return v, f"ISS:{key}"
    except Exception:
        pass
    # CSV fallback
    path = CLEAN / "indices_daily.csv"
    if path.exists():
        last = None
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("index") or "").upper() == secid.upper():
                    last = row
        if last:
            v = _num(last.get("close"))
            if v:
                return v, f"CSV:{last.get('date')}"
    return None, ""


def fetch_spot_cets(secid: str) -> tuple[float | None, str]:
    url = (
        "https://iss.moex.com/iss/engines/currency/markets/selt/boards/CETS/"
        f"securities/{secid}.json?iss.meta=off&iss.only=marketdata"
        "&marketdata.columns=LAST,MARKETPRICE,LCLOSEPRICE"
    )
    try:
        rows = _table(_iss_json(url), "marketdata")
        if rows:
            r = rows[0]
            for key in ("LAST", "MARKETPRICE", "LCLOSEPRICE"):
                v = _num(r.get(key))
                if v is not None and v > 0:
                    return v, f"ISS:{key}"
    except Exception:
        pass
    return None, ""


def fetch_spot_share(secid: str) -> tuple[float | None, str]:
    url = (
        "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/"
        f"securities/{secid}.json?iss.meta=off&iss.only=marketdata"
        "&marketdata.columns=LAST,MARKETPRICE,LCLOSEPRICE"
    )
    try:
        rows = _table(_iss_json(url), "marketdata")
        if rows:
            r = rows[0]
            for key in ("LAST", "LCLOSEPRICE", "MARKETPRICE"):
                v = _num(r.get(key))
                if v is not None and v > 0:
                    return v, f"ISS:{key}"
    except Exception:
        pass
    path = CLEAN / "prices_daily.csv"
    if path.exists():
        last = None
        aliases = {secid.upper(), EQUITY_ALIASES.get(secid.upper(), "")}
        aliases.discard("")
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("ticker") or "").upper() in aliases:
                    last = row
        if last:
            v = _num(last.get("close_adj") or last.get("close"))
            if v:
                return v, f"CSV:{last.get('date')}"
    return None, ""


def load_rusfar() -> tuple[float | None, str]:
    path = CLEAN / "indices_rotation_daily.csv"
    last = None
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("index") or "").upper() == "RUSFAR":
                    last = row
    if last:
        v = _num(last.get("close"))
        if v is not None:
            return v, str(last.get("date") or "")
    path2 = CLEAN / "indices_daily.csv"
    if path2.exists():
        with path2.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("index") or "").upper() == "RUSFAR":
                    last = row
        if last:
            v = _num(last.get("close"))
            if v is not None:
                return v, str(last.get("date") or "")
    return None, ""


def _parse_day(raw: str | None) -> date | None:
    text = str(raw or "").strip()[:10]
    if len(text) < 10 or text.startswith("2100"):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def trading_days_until(expiry: date, today: date) -> int:
    """Сколько торговых (будних) дней осталось до LASTTRADEDATE, не считая сегодня.

    Биржевой календарь праздников в задании не задан — считаем пн–пт.
    В день экспирации и после → 0.
    """
    if expiry <= today:
        return 0
    n = 0
    day = today + timedelta(days=1)
    while day <= expiry:
        if day.weekday() < 5:
            n += 1
        day += timedelta(days=1)
    return n


# Ролл ближнего квартального: если до LASTTRADEDATE осталось < 3 торговых дней —
# берём следующий контракт по ASSETCODE (тикеры месяцев не зашиваем).
QUARTERLY_ROLL_TRADING_DAYS = 3


def nearest_quarterly(
    securities: list[dict[str, Any]],
    marketdata: dict[str, dict[str, Any]],
    asset: str,
    *,
    today: date,
) -> dict[str, Any] | None:
    """Ближайший квартальный по ASSETCODE (MIX/Si/CNY/GOLD) и LASTTRADEDATE.

    Тикеры конкретных месяцев (SiH7 и т.п.) не хардкодятся: берём актуальный
    front из снимка FORTS; при <3 торговых днях до экспирации — следующий.
    """
    cands: list[tuple[date, str]] = []
    for row in securities:
        if (row.get("ASSETCODE") or "") != asset:
            continue
        sid = str(row.get("SECID") or "")
        ltd_raw = str(row.get("LASTTRADEDATE") or "")
        # Вечные (*F, LASTTRADEDATE≈2100) — не квартальные.
        if ltd_raw.startswith("2100"):
            continue
        if sid.endswith("F") and not any(ch.isdigit() for ch in sid):
            continue
        d = _parse_day(ltd_raw or row.get("LASTDELDATE"))
        if d is None:
            continue
        cands.append((d, sid))
    if not cands:
        return None

    # Все ещё торгуемые (expiry >= today), по возрастанию LASTTRADEDATE.
    live = sorted([(d, s) for d, s in cands if d >= today])
    if not live:
        # Все истекли — последний известный (редко; soft-fail на метриках).
        pick = sorted(cands)[-1]
        rolled = False
    else:
        front = live[0]
        td_left = trading_days_until(front[0], today)
        if td_left < QUARTERLY_ROLL_TRADING_DAYS and len(live) >= 2:
            pick = live[1]
            rolled = True
        else:
            pick = front
            rolled = False

    expiry, secid = pick
    px, src = _px_md(marketdata.get(secid))
    days = max((expiry - today).days, 1)
    td_left = trading_days_until(expiry, today)
    return {
        "secid": secid,
        "expiry": expiry.isoformat(),
        "days": days,
        "trading_days_left": td_left,
        "rolled": rolled,
        "px": px,
        "px_src": src,
        "asset": asset,
    }


def basis_pct(fut: float | None, spot: float | None) -> float | None:
    if fut is None or spot is None or spot <= 0:
        return None
    return round((fut / spot - 1.0) * 100.0, 4)


def implied_ann(fut: float | None, spot: float | None, days: int) -> float | None:
    if fut is None or spot is None or spot <= 0 or days <= 0:
        return None
    return round((fut / spot - 1.0) * (365.0 / days) * 100.0, 3)


def funding_ann(basis: float | None) -> float | None:
    """Годовой эквивалент ежедневного премиума вечного контракта."""
    if basis is None:
        return None
    return round(basis * 365.0, 2)


def _rusfar_compare_phrase(spread: float) -> str:
    """Слово сравнения всегда от знака спреда (выше/ниже), не от abs()."""
    if spread >= 0:
        return f"выше RUSFAR на {spread:+.1f} п.п."
    return f"ниже RUSFAR на {abs(spread):.1f} п.п."


def verdict_macro(
    *,
    basis_perp: float | None,
    implied: float | None,
    spread: float | None,
    basis_q: float | None,
) -> dict[str, str]:
    # Priority: quarterly vs RUSFAR, then perpetual skew
    if spread is not None and spread >= THRESH_SPREAD_HOT:
        return {
            "code": "long_heat",
            "title": "Перегрев лонгов",
            "text": (
                f"Вменённая ставка {_rusfar_compare_phrase(spread)} — "
                "не брать плечи, дождаться нормализации базиса."
            ),
        }
    if spread is not None and spread <= -THRESH_SPREAD_HOT:
        return {
            "code": "hedge",
            "title": "Хедж-давление / бэквордация",
            "text": (
                f"Вменённая ставка {_rusfar_compare_phrase(spread)} — "
                "крупные игроки страхуют портфели; осторожно с агрессивным шортом."
            ),
        }
    if basis_q is not None and basis_q <= -0.8:
        return {
            "code": "backwardation",
            "title": "Бэквордация",
            "text": "Квартальный фьючерс заметно ниже спота — хедж/дефицит; не догонять шорт толпы.",
        }
    if basis_perp is not None and basis_perp >= THRESH_BASIS_HOT:
        return {
            "code": "perp_long",
            "title": "Вечный: перегрев лонгов",
            "text": f"Базис вечного {basis_perp:+.2f}% — толпа в лонге; фильтр: не докупать на хаях.",
        }
    if basis_perp is not None and basis_perp <= -THRESH_BASIS_HOT:
        return {
            "code": "perp_short",
            "title": "Вечный: давление шортов",
            "text": f"Базис вечного {basis_perp:+.2f}% — топливо для отскока при бычьем сигнале.",
        }
    return {
        "code": "balanced",
        "title": "Баланс ликвидности в норме",
        "text": "Спред к RUSFAR и базис вечного без экстремумов — можно опираться на другие сигналы.",
    }


def verdict_equity(basis: float | None) -> dict[str, str]:
    if basis is None:
        return {"code": "na", "title": "Нет данных", "text": "Нет спота или фьючерса.", "skew": "na"}
    if basis >= THRESH_BASIS_HOT:
        return {
            "code": "long_crowd",
            "skew": "long",
            "title": "Перегрев лонгов",
            "text": "🔴 Толпа набилась в лонг с плечом — опасно покупать на хаях, риск сквиза вниз.",
        }
    if basis <= -THRESH_BASIS_HOT:
        return {
            "code": "short_crowd",
            "skew": "short",
            "title": "Шорты / бэквордация",
            "text": "🟢 Фьючерс дешевле спота (толпа в шортах) — топливо для выноса вверх при сигнале покупки.",
        }
    if abs(basis) < THRESH_BASIS_MILD:
        return {
            "code": "neutral",
            "skew": "neutral",
            "title": "Нейтрально",
            "text": "⚪ Нейтрально — перекоса плечей нет.",
        }
    if basis > 0:
        return {
            "code": "mild_long",
            "skew": "long",
            "title": "Лёгкий перекос в лонг",
            "text": "Базис слегка положительный — умеренный аппетит к плечу, без экстремума.",
        }
    return {
        "code": "mild_short",
        "skew": "short",
        "title": "Лёгкий перекос в шорт",
        "text": "Базис слегка отрицательный — мягкое хедж-давление.",
    }


def _gold_fut_to_rub_g(gold_usd_oz: float, usd_rub: float) -> float:
    return gold_usd_oz * usd_rub / GOLD_OZ


def build_macro_row(
    spec: dict[str, Any],
    securities: list[dict[str, Any]],
    marketdata: dict[str, dict[str, Any]],
    *,
    rusfar: float | None,
    usd_spot: float | None,
    today: date,
) -> dict[str, Any]:
    errors: list[str] = []
    spot_px = None
    spot_src = ""
    try:
        if spec["spot_kind"] == "index":
            spot_px, spot_src = fetch_spot_index(spec["spot_secid"])
        else:
            spot_px, spot_src = fetch_spot_cets(spec["spot_secid"])
    except Exception as exc:  # noqa: BLE001
        errors.append(f"spot:{exc}")

    perp_secid = spec["perp_secid"]
    perp_px, perp_src = _px_md(marketdata.get(perp_secid))
    # Perp already in spot units for macros
    perp_basis = basis_pct(perp_px, spot_px)
    perp_fund = funding_ann(perp_basis)

    q = nearest_quarterly(securities, marketdata, spec["asset"], today=today)
    q_cmp = None
    q_basis = None
    q_impl = None
    q_spread = None
    if q and q.get("px") is not None and spot_px is not None:
        try:
            if spec["id"] == "gold":
                if usd_spot is None:
                    errors.append("gold:no_usd")
                else:
                    q_cmp = _gold_fut_to_rub_g(float(q["px"]), float(usd_spot))
            else:
                q_cmp = float(q["px"]) / float(spec["mult"] or 1.0)
            q_basis = basis_pct(q_cmp, spot_px)
            q_impl = implied_ann(q_cmp, spot_px, int(q["days"]))
            if q_impl is not None and rusfar is not None:
                q_spread = round(q_impl - rusfar, 3)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"quarterly:{exc}")

    verd = verdict_macro(
        basis_perp=perp_basis,
        implied=q_impl,
        spread=q_spread,
        basis_q=q_basis,
    )
    return {
        "id": spec["id"],
        "title": spec["title"],
        "spot": {"secid": spec["spot_secid"], "px": spot_px, "src": spot_src},
        "perpetual": {
            "secid": perp_secid,
            "px": perp_px,
            "src": perp_src,
            "basis_pct": perp_basis,
            "funding_ann": perp_fund,
        },
        "quarterly": {
            **(q or {}),
            "px_cmp": q_cmp,
            "basis_pct": q_basis,
            "implied_ann": q_impl,
            "spread_rusfar": q_spread,
        }
        if q
        else None,
        "verdict": verd,
        "errors": errors,
    }


def find_equity_perps(
    securities: list[dict[str, Any]],
    marketdata: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    term = set(EQUITY_UNIVERSE) | set(EQUITY_ALIASES.keys()) | set(EQUITY_ALIASES.values())
    out = []
    for row in securities:
        sid = str(row.get("SECID") or "")
        ltd = str(row.get("LASTTRADEDATE") or "")
        if not ltd.startswith("2100") or not sid.endswith("F"):
            continue
        base = sid[:-1]
        # Map ASSETCODE if cleaner
        asset = str(row.get("ASSETCODE") or "")
        mapped = base
        if base in EQUITY_ALIASES:
            mapped = EQUITY_ALIASES[base]
        if mapped not in EQUITY_UNIVERSE and base not in EQUITY_UNIVERSE:
            # try strip trailing from asset
            if asset.endswith("F") and asset[:-1] in EQUITY_UNIVERSE:
                mapped = asset[:-1]
            elif asset in EQUITY_UNIVERSE:
                mapped = asset
            else:
                continue
        if mapped not in EQUITY_UNIVERSE:
            continue
        px, src = _px_md(marketdata.get(sid))
        md = marketdata.get(sid) or {}
        out.append(
            {
                "fut_secid": sid,
                "ticker": mapped,
                "px": px,
                "src": src,
                "oi": md.get("OPENPOSITION"),
                "trades": md.get("NUMTRADES"),
            }
        )
    # unique by ticker (prefer higher OI)
    best: dict[str, dict[str, Any]] = {}
    for row in out:
        prev = best.get(row["ticker"])
        if prev is None or (row.get("oi") or 0) > (prev.get("oi") or 0):
            best[row["ticker"]] = row
    return sorted(best.values(), key=lambda r: r["ticker"])


def build_equity_row(fut: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    spot_px, spot_src = None, ""
    try:
        spot_px, spot_src = fetch_spot_share(fut["ticker"])
    except Exception as exc:  # noqa: BLE001
        errors.append(str(exc))
    basis = basis_pct(fut.get("px"), spot_px)
    fund = funding_ann(basis)
    verd = verdict_equity(basis)
    return {
        "ticker": fut["ticker"],
        "fut_secid": fut["fut_secid"],
        "spot": spot_px,
        "spot_src": spot_src,
        "fut": fut.get("px"),
        "fut_src": fut.get("src"),
        "basis_pct": basis,
        "funding_ann": fund,
        "oi": fut.get("oi"),
        "verdict": verd,
        "errors": errors,
    }


def build_forts_basis_payload(*, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    as_of = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    rusfar, rusfar_asof = load_rusfar()

    try:
        securities, md_rows = fetch_forts_snapshot()
    except Exception as exc:  # noqa: BLE001
        cached = load_cached_payload()
        if cached and cached.get("ok") and (cached.get("macro") or cached.get("equities")):
            cached = dict(cached)
            cached["note"] = (
                f"ISS FORTS soft-fail ({exc}); показан кэш {cached.get('as_of') or ''}"
            )
            cached["stale"] = True
            cached["rusfar"] = rusfar if rusfar is not None else cached.get("rusfar")
            cached["rusfar_asof"] = rusfar_asof or cached.get("rusfar_asof")
            return cached
        return {
            "ok": False,
            "as_of": as_of,
            "note": f"ISS FORTS soft-fail: {exc}",
            "macro": [],
            "equities": [],
            "screener": {},
            "rusfar": rusfar,
            "rusfar_asof": rusfar_asof,
        }

    marketdata = {r["SECID"]: r for r in md_rows if r.get("SECID")}

    # USD spot first (for gold conversion)
    usd_spot, usd_src = fetch_spot_cets("USD000UTSTOM")
    if usd_spot is None:
        # fallback USDRUBF
        usd_spot, usd_src = _px_md(marketdata.get("USDRUBF"))

    macro: list[dict[str, Any]] = []
    for spec in MACRO_SPECS:
        try:
            macro.append(
                build_macro_row(
                    spec,
                    securities,
                    marketdata,
                    rusfar=rusfar,
                    usd_spot=usd_spot,
                    today=today,
                )
            )
        except Exception as exc:  # noqa: BLE001
            macro.append(
                {
                    "id": spec["id"],
                    "title": spec["title"],
                    "verdict": {
                        "code": "error",
                        "title": "Нет данных",
                        "text": f"soft-fail: {exc}",
                    },
                    "errors": [str(exc)],
                }
            )

    equities: list[dict[str, Any]] = []
    for fut in find_equity_perps(securities, marketdata):
        try:
            equities.append(build_equity_row(fut))
        except Exception as exc:  # noqa: BLE001
            equities.append(
                {
                    "ticker": fut.get("ticker"),
                    "fut_secid": fut.get("fut_secid"),
                    "verdict": {
                        "code": "error",
                        "title": "Ошибка",
                        "text": str(exc),
                        "skew": "na",
                    },
                    "errors": [str(exc)],
                }
            )

    screener = {
        r["ticker"]: {
            "basis_pct": r.get("basis_pct"),
            "funding_ann": r.get("funding_ann"),
            "skew": (r.get("verdict") or {}).get("skew"),
            "fut_secid": r.get("fut_secid"),
        }
        for r in equities
        if r.get("ticker")
    }

    return {
        "ok": True,
        "as_of": as_of,
        "today": today.isoformat(),
        "rusfar": rusfar,
        "rusfar_asof": rusfar_asof,
        "usd_spot": usd_spot,
        "usd_src": usd_src,
        "macro": macro,
        "equities": equities,
        "screener": screener,
        "thresholds": {
            "basis_hot": THRESH_BASIS_HOT,
            "basis_mild": THRESH_BASIS_MILD,
            "spread_hot": THRESH_SPREAD_HOT,
        },
        "note": (
            "Базис % = (фьючерс − спот) / спот. Квартальный front — динамически по ASSETCODE "
            "(MIX/Si/CNY/GOLD) и LASTTRADEDATE; при <3 торговых днях до экспирации — следующий. "
            "Вменённая ставка annualized к экспирации; спред к RUSFAR. "
            "Вечный: funding_ann ≈ базис% × 365. Не ИИР."
        ),
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
    }


def write_forts_basis_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "forts_basis.json"
    data = payload if payload is not None else build_forts_basis_payload()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_forts_basis_payload()
    out = write_forts_basis_json(p)
    print("ok", p.get("ok"), "as_of", p.get("as_of"), "rusfar", p.get("rusfar"), "→", out)
    for m in p.get("macro") or []:
        print(
            m.get("id"),
            "spot",
            (m.get("spot") or {}).get("px"),
            "perp",
            (m.get("perpetual") or {}).get("basis_pct"),
            "q",
            ((m.get("quarterly") or {}) or {}).get("implied_ann"),
            "→",
            (m.get("verdict") or {}).get("title"),
        )
    for e in p.get("equities") or []:
        print(e.get("ticker"), e.get("basis_pct"), (e.get("verdict") or {}).get("title"))
