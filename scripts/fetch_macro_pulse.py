"""Глубокие макро-индикаторы РФ (Макро-пульс).

Soft-fail + кэш data/macro_pulse.json.
5 индикаторов: ожидания ставки, breakeven, Brent₽, кредитный импульс, долларизация.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
import subprocess
import tempfile
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DATA = ROOT / "data"
CACHE = DATA / "macro_pulse.json"
DERIVED = DATA / "derived"

M2_XLSX = "https://www.cbr.ru/vfs/statistics/credit_statistics/monetary_agg.xlsx"
CORP_DEBT_XLSX = (
    "https://www.cbr.ru/vfs/statistics/BankSector/Loans_to_corporations/"
    "01_02_A_Debt_corp_by_activity.xlsx"
)
SORS_PAGE = "https://www.cbr.ru/statistics/bank_sector/sors/"
LINKER_SECIDS = (
    "SU52002RMFS1",
    "SU52003RMFS9",
    "SU52004RMFS7",
    "SU52005RMFS4",
)
BRENT_BUDGET_LOW = 6000.0
BRENT_BUDGET_HIGH = 7500.0


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        if isinstance(v, str):
            v = v.replace(",", ".").replace("\xa0", "").replace(" ", "").strip()
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    return x


def _curl(url: str, *, timeout_s: int = 45) -> bytes:
    tmp = Path(tempfile.mkstemp(prefix="mpulse_", suffix=".bin")[1])
    try:
        subprocess.run(
            ["curl", "-sk", "-L", "--max-time", str(timeout_s), "-o", str(tmp), url],
            check=True,
            timeout=timeout_s + 20,
        )
        raw = tmp.read_bytes()
        if len(raw) < 40:
            raise ValueError("empty response")
        return raw
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _ensure_openpyxl():
    try:
        import openpyxl  # type: ignore

        return openpyxl
    except ImportError:
        subprocess.run(
            ["python3", "-m", "pip", "install", "-q", "openpyxl"],
            check=False,
            timeout=120,
        )
        import openpyxl  # type: ignore

        return openpyxl


def load_cache() -> dict[str, Any] | None:
    if not CACHE.exists():
        return None
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_cache(payload: dict[str, Any]) -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        DERIVED.mkdir(parents=True, exist_ok=True)
        (DERIVED / "macro_pulse.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass
    return CACHE


def pack_xy(series: list[tuple[str, float]], *, digits: int = 3) -> list[dict[str, Any]]:
    return [{"d": d, "v": round(float(v), digits)} for d, v in series if v is not None]


def tail_n(series: list[tuple[str, float]], n: int) -> list[tuple[str, float]]:
    return series[-n:] if len(series) > n else list(series)


def month_chg(series: list[tuple[str, float]], *, approx_days: int = 21) -> float | None:
    if len(series) < 2:
        return None
    last = series[-1][1]
    target = series[-1][0]
    # найти точку ~месяц назад
    prev = None
    for d, v in reversed(series[:-1]):
        prev = (d, v)
        if d <= target:
            # ISO dates comparable
            try:
                if (date.fromisoformat(target) - date.fromisoformat(d)).days >= approx_days:
                    break
            except ValueError:
                break
    if prev is None:
        return None
    return round(last - prev[1], 3)


# ─── series loaders ──────────────────────────────────────────────────────────


def load_index_series(secid: str) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for path in (CLEAN / "indices_rotation_daily.csv", CLEAN / "indices_daily.csv"):
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("index") or "").upper() != secid.upper():
                    continue
                d = (row.get("date") or "")[:10]
                v = _num(row.get("close"))
                if d and v is not None:
                    out.append((d, v))
    by = {d: v for d, v in out}
    return sorted(by.items())


def load_candle_series(ticker: str) -> list[tuple[str, float]]:
    path = CLEAN / "candles_extra_daily.csv"
    out: list[tuple[str, float]] = []
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            t = (row.get("ticker") or row.get("secid") or "").upper()
            if t != ticker.upper():
                continue
            d = (row.get("date") or "")[:10]
            v = _num(row.get("close") or row.get("CLOSE"))
            if d and v is not None:
                out.append((d, v))
    out.sort()
    return out


def ofz_curve_tenor(tenor_col: str) -> list[tuple[str, float]]:
    path = CLEAN / "ofz_curve_daily.csv"
    out: list[tuple[str, float]] = []
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("date") or "")[:10]
            v = _num(row.get(tenor_col))
            if d and v is not None:
                out.append((d, v))
    out.sort()
    return out


def ofz_ytm_by_years(lo: float, hi: float) -> list[tuple[str, float]]:
    """Медиана YTM ОФЗ-ПД с остаточным сроком lo–hi лет (исключая линкеры 520xx)."""
    path = CLEAN / "ofz_daily.csv"
    if not path.exists():
        return []
    by: dict[str, list[float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sec = (row.get("secid") or "").upper()
            if sec.startswith("SU520"):
                continue
            d = (row.get("date") or "")[:10]
            mat = (row.get("maturity") or "")[:10]
            y = _num(row.get("ytm"))
            if not d or not mat or y is None or y <= 0:
                continue
            try:
                years = (date.fromisoformat(mat) - date.fromisoformat(d)).days / 365.25
            except ValueError:
                continue
            if lo <= years <= hi:
                by.setdefault(d, []).append(y)
    return sorted((d, float(statistics.median(vs))) for d, vs in by.items() if vs)


def kbd_1y_series() -> list[tuple[str, float]]:
    curve = dict(ofz_curve_tenor("t_1y"))
    proxy = dict(ofz_ytm_by_years(0.7, 1.4))
    merged = dict(proxy)
    merged.update(curve)
    return sorted(merged.items())


def linker_real_yield_series() -> list[tuple[str, float]]:
    path = CLEAN / "ofz_daily.csv"
    if not path.exists():
        return []
    by: dict[str, list[float]] = {}
    want = {s.upper() for s in LINKER_SECIDS}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sec = (row.get("secid") or "").upper()
            if sec not in want:
                continue
            d = (row.get("date") or "")[:10]
            y = _num(row.get("ytm"))
            if d and y is not None:
                by.setdefault(d, []).append(y)
    return sorted((d, float(statistics.median(vs))) for d, vs in by.items() if vs)


def linker_duration_days_latest() -> float | None:
    path = CLEAN / "ofz_daily.csv"
    if not path.exists():
        return None
    want = {s.upper() for s in LINKER_SECIDS}
    last_d = ""
    durs: list[float] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sec = (row.get("secid") or "").upper()
            if sec not in want:
                continue
            d = (row.get("date") or "")[:10]
            dur = _num(row.get("duration_days"))
            if not d or dur is None:
                continue
            if d > last_d:
                last_d = d
                durs = [dur]
            elif d == last_d:
                durs.append(dur)
    if not durs:
        return None
    return float(statistics.median(durs))


def nominal_ytm_for_duration(dur_days: float | None) -> list[tuple[str, float]]:
    """Номинал сопоставимой дюрации: кривая t_5/t_7 или медиана ОФЗ ~5–8 лет."""
    years = (dur_days or 2000) / 365.25
    if years < 4:
        col = "t_3y"
        lo, hi = 2.5, 4.5
    elif years < 6.5:
        col = "t_5y"
        lo, hi = 4.0, 6.5
    else:
        col = "t_7y"
        lo, hi = 6.0, 9.0
    curve = dict(ofz_curve_tenor(col))
    proxy = dict(ofz_ytm_by_years(lo, hi))
    merged = dict(proxy)
    merged.update(curve)
    return sorted(merged.items())


def brent_rub_series() -> list[tuple[str, float]]:
    br = load_candle_series("BR")
    usd = load_candle_series("USDRUBF")
    if not usd:
        usd = load_index_series("USDTODO") or load_index_series("USD000UTSTOM")
    usd_map = dict(usd)
    out: list[tuple[str, float]] = []
    for d, px in br:
        u = usd_map.get(d)
        if u is None:
            prev = [x for x in usd if x[0] <= d]
            u = prev[-1][1] if prev else None
        if u and px:
            out.append((d, px * u))
    return out


def fetch_m2_m2x_levels() -> list[dict[str, Any]]:
    """Абсолютные уровни М2 и M2X (млрд ₽) с листа «Денежные агрегаты»."""
    openpyxl = _ensure_openpyxl()
    raw = _curl(M2_XLSX, timeout_s=60)
    tmp = Path(tempfile.mkstemp(prefix="m2x_", suffix=".xlsx")[1])
    try:
        tmp.write_bytes(raw)
        wb = openpyxl.load_workbook(tmp, read_only=True, data_only=True)
        ws = wb["Денежные агрегаты"]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        header = rows[0]
        m2_row = None
        m2x_row = None
        for row in rows[1:]:
            lab = str(row[0] or "")
            lab_u = lab.upper().replace(" ", "")
            if "ДЕНЕЖНЫЙАГРЕГАТМ2" in lab_u.replace("Ё", "Е") and "M2X" not in lab_u:
                if m2_row is None:
                    m2_row = row
            if "M2X" in lab_u or "ШИРОКАЯДЕНЕЖНАЯМАССА" in lab_u.replace("Ё", "Е"):
                m2x_row = row
        if m2_row is None or m2x_row is None:
            # fallback label scan
            for row in rows[1:]:
                lab = str(row[0] or "")
                if m2_row is None and re.search(r"агрегат\s*М2\b", lab, re.I) and "M2X" not in lab:
                    m2_row = row
                if m2x_row is None and ("M2X" in lab or "широкая" in lab.lower()):
                    m2x_row = row
        if m2_row is None or m2x_row is None:
            raise ValueError("M2/M2X rows not found")
        out: list[dict[str, Any]] = []
        for d, a, b in zip(header[1:], m2_row[1:], m2x_row[1:]):
            if d is None:
                continue
            m2 = _num(a)
            m2x = _num(b)
            if m2 is None or m2x is None or m2x <= 0:
                continue
            if hasattr(d, "strftime"):
                month = d.strftime("%Y-%m")
            else:
                month = str(d)[:7]
            out.append(
                {
                    "month": month,
                    "m2": m2,
                    "m2x": m2x,
                    "fx_share": round(100.0 * (m2x - m2) / m2x, 3),
                }
            )
        out.sort(key=lambda r: r["month"])
        return out
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def fetch_corp_debt_levels() -> list[tuple[str, float]]:
    openpyxl = _ensure_openpyxl()
    raw = _curl(CORP_DEBT_XLSX, timeout_s=60)
    tmp = Path(tempfile.mkstemp(prefix="corp_", suffix=".xlsx")[1])
    try:
        tmp.write_bytes(raw)
        wb = openpyxl.load_workbook(tmp, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 3:
            return []
        header = rows[1]
        total = None
        for row in rows[2:]:
            lab = str(row[0] or "").strip().upper()
            if lab.startswith("ВСЕГО"):
                total = row
                break
        if total is None:
            raise ValueError("ВСЕГО row missing")
        out: list[tuple[str, float]] = []
        for d, v in zip(header[1:], total[1:]):
            val = _num(v)
            if d is None or val is None:
                continue
            if hasattr(d, "strftime"):
                month = d.strftime("%Y-%m")
            else:
                month = str(d)[:7]
            out.append((month, val))
        out.sort()
        return out
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def fetch_retail_debt_levels(*, months: int = 30) -> list[tuple[str, float]]:
    """Задолженность физлиц: последние N помесячных файлов 01_22_Loans_ind_YYYYMM01.xlsx."""
    openpyxl = _ensure_openpyxl()
    try:
        html = _curl(SORS_PAGE, timeout_s=40).decode("utf-8", errors="ignore")
    except Exception:
        return []
    links = sorted(
        set(
            re.findall(
                r'href="(/vfs/statistics/BankSector/Loans_to_individuals/01_22_Loans_ind_(\d{8})\.xlsx)"',
                html,
                flags=re.I,
            )
        ),
        key=lambda x: x[1],
    )
    links = links[-months:]
    out: list[tuple[str, float]] = []
    for path, ymd in links:
        try:
            raw = _curl("https://www.cbr.ru" + path, timeout_s=35)
            if raw[:2] != b"PK":
                continue
            tmp = Path(tempfile.mkstemp(prefix="ret_", suffix=".xlsx")[1])
            try:
                tmp.write_bytes(raw)
                wb = openpyxl.load_workbook(tmp, read_only=True, data_only=True)
                ws = wb[wb.sheetnames[0]]
                debt = None
                for row in ws.iter_rows(values_only=True, max_row=12):
                    lab = str(row[0] or "").upper()
                    if "РОССИЙСКАЯ ФЕДЕРАЦИЯ" in lab or lab.startswith("РОССИЙСКАЯ"):
                        # col index 4 = задолженность всего (0-based from sample)
                        debt = _num(row[4] if len(row) > 4 else None)
                        break
                if debt is None:
                    continue
                month = f"{ymd[:4]}-{ymd[4:6]}"
                out.append((month, debt))
            finally:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
        except Exception:
            continue
    by = {d: v for d, v in out}
    return sorted(by.items())


def yoy_and_impulse(levels: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Импульс = Δ(YoY п.п.) за месяц; возвращаем ряд импульса."""
    by = {m: v for m, v in levels}
    months = sorted(by)
    yoy: list[tuple[str, float]] = []
    for m in months:
        y, mo = int(m[:4]), int(m[5:7])
        prev = f"{y - 1}-{mo:02d}"
        if prev not in by or by[prev] <= 0:
            continue
        yoy.append((m, 100.0 * (by[m] / by[prev] - 1.0)))
    impulse: list[tuple[str, float]] = []
    for i in range(1, len(yoy)):
        impulse.append((yoy[i][0], yoy[i][1] - yoy[i - 1][1]))
    return impulse


def merge_credit_levels(
    corp: list[tuple[str, float]], retail: list[tuple[str, float]]
) -> list[tuple[str, float]]:
    if not corp and not retail:
        return []
    if not retail:
        return corp
    if not corp:
        return retail
    rm = dict(retail)
    cm = dict(corp)
    months = sorted(set(cm) | set(rm))
    out: list[tuple[str, float]] = []
    for m in months:
        c = cm.get(m)
        r = rm.get(m)
        if c is not None and r is not None:
            out.append((m, c + r))
        elif c is not None:
            out.append((m, c))
        elif r is not None:
            out.append((m, r))
    return out


# ─── indicators ──────────────────────────────────────────────────────────────


def indicator_rate_expectations(
    kbd1: list[tuple[str, float]], rusfar: list[tuple[str, float]]
) -> dict[str, Any]:
    rmap = dict(rusfar)
    spread: list[tuple[str, float]] = []
    last_r = None
    for d, k in kbd1:
        if d in rmap:
            last_r = rmap[d]
        if last_r is None:
            continue
        spread.append((d, k - last_r))
    spread = tail_n(spread, 250)
    if len(spread) < 5:
        return {
            "id": "rate_expectations",
            "title": "Ожидания ставки ЦБ",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет ряда КБД 1Y или RUSFAR.",
            "chart": {"kind": "line_zero", "series": [], "zero": 0},
        }
    last = spread[-1][1]
    chg = month_chg(spread)
    if last < -1.0:
        tone, zone = "bull", "easing"
        action = (
            "Рынок заложил цикл снижения ставки ЦБ: время фиксировать доходность "
            "в длинных ОФЗ-ПД и акциях роста."
        )
    elif last > 0.5:
        tone, zone = "bear", "tightening"
        action = (
            "Рынок ждёт ужесточения ДКП: приоритет флоатерам и фонду ликвидности."
        )
    else:
        tone, zone = "neutral", "stable"
        action = (
            f"Ближний конец около нейтрали (КБД1Y−RUSFAR {last:+.2f} п.п.) — "
            "смешанный профиль дюрации."
        )
    return {
        "id": "rate_expectations",
        "title": "Ожидания ставки ЦБ",
        "subtitle": "КБД 1Y − RUSFAR",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 2),
        "unit": "п.п.",
        "chg_1m": chg,
        "action": action,
        "detail": "Спред ближнего конца кривой ОФЗ к ставке денежного рынка RUSFAR.",
        "chart": {
            "kind": "line_zero",
            "label": "КБД1Y − RUSFAR",
            "series": pack_xy(spread, digits=2),
            "zero": 0,
            "lo": -1.0,
            "hi": 0.5,
        },
    }


def indicator_breakeven(
    real: list[tuple[str, float]], nominal: list[tuple[str, float]]
) -> dict[str, Any]:
    nmap = dict(nominal)
    bei: list[tuple[str, float]] = []
    real_s: list[tuple[str, float]] = []
    last_n = None
    for d, ry in real:
        if d in nmap:
            last_n = nmap[d]
        if last_n is None:
            continue
        bei.append((d, last_n - ry))
        real_s.append((d, ry))
    bei = tail_n(bei, 250)
    real_s = tail_n(real_s, 250)
    if len(bei) < 5:
        return {
            "id": "breakeven",
            "title": "Реальная доходность и Breakeven",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет YTM ОФЗ-ИН / ОФЗ-ПД сопоставимой дюрации.",
            "chart": {"kind": "dual_line", "bei": [], "real": []},
        }
    last_bei = bei[-1][1]
    last_real = real_s[-1][1] if real_s else None
    chg = month_chg(bei)
    if last_real is not None and last_real > 5.0:
        tone, zone = "bull", "rich_real"
        action = (
            f"Реальная ставка ОФЗ-ИН {last_real:.1f}% > +5%: исторически выгодная точка "
            f"входа в линкеры; рынок закладывает инфляцию ~{last_bei:.1f}% (breakeven)."
        )
    elif last_bei > 8.0:
        tone, zone = "bear", "high_bei"
        action = (
            f"Высокий breakeven ({last_bei:.1f}%): долговой рынок закладывает устойчиво "
            "высокую инфляцию — осторожнее с длинной дюрацией номинала."
        )
    else:
        tone, zone = "neutral", "balanced"
        action = (
            f"Breakeven ≈ {last_bei:.1f}%, реальная доходность "
            f"{'—' if last_real is None else f'{last_real:.1f}%'} — смотрите связку с ИПЦ/ставкой ЦБ."
        )
    return {
        "id": "breakeven",
        "title": "Реальная доходность и Breakeven",
        "subtitle": "ОФЗ-ПД − ОФЗ-ИН",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last_bei, 2),
        "unit": "п.п.",
        "real_yield": None if last_real is None else round(last_real, 2),
        "chg_1m": chg,
        "action": action,
        "detail": "Breakeven = YTM номинала сопоставимой дюрации − медиана YTM ОФЗ-ИН (линкеры).",
        "chart": {
            "kind": "dual_line",
            "bei": pack_xy(bei, digits=2),
            "real": pack_xy(real_s, digits=2),
            "zero": 0,
            "real_hi": 5.0,
        },
    }


def indicator_brent_rub(series: list[tuple[str, float]]) -> dict[str, Any]:
    series = tail_n(series, 250)
    if len(series) < 20:
        return {
            "id": "brent_rub",
            "title": "Рублёвая цена барреля",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет ряда Brent × USD/RUB.",
            "chart": {"kind": "line_bands", "series": []},
        }
    last = series[-1][1]
    chg = month_chg(series)
    if last < BRENT_BUDGET_LOW:
        tone, zone = "bear", "deficit"
        action = (
            "Давление на бюджет и маржу нефтяников: риск ослабления рубля и налоговых инициатив."
        )
    elif last > BRENT_BUDGET_HIGH:
        tone, zone = "bull", "surplus"
        action = "Комфортный рублёвый поток: поддержка бюджета и дивидендов экспортёров."
    else:
        tone, zone = "neutral", "mid"
        action = (
            f"Brent₽ в зоне бюджетного коридора ({BRENT_BUDGET_LOW:.0f}–{BRENT_BUDGET_HIGH:.0f}) — "
            "нейтральный фон для экспортёров."
        )
    return {
        "id": "brent_rub",
        "title": "Рублёвая цена барреля",
        "subtitle": "Brent × USD/RUB",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 0),
        "unit": "₽/барр.",
        "chg_1m": None if chg is None else round(chg, 0),
        "action": action,
        "detail": f"Ориентиры бюджетного правила: {BRENT_BUDGET_LOW:.0f} / {BRENT_BUDGET_HIGH:.0f} ₽/барр.",
        "chart": {
            "kind": "line_bands",
            "label": "Brent₽",
            "series": pack_xy(series, digits=0),
            "lo": BRENT_BUDGET_LOW,
            "hi": BRENT_BUDGET_HIGH,
        },
    }


def indicator_credit_impulse(
    levels: list[tuple[str, float]], *, source_note: str
) -> dict[str, Any]:
    impulse = yoy_and_impulse(levels)
    impulse = tail_n(impulse, 24)
    if len(impulse) < 3:
        return {
            "id": "credit_impulse",
            "title": "Кредитный импульс РФ",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет достаточной истории кредитного портфеля ЦБ.",
            "chart": {"kind": "bars_zero", "bars": []},
        }
    last = impulse[-1][1]
    prev = impulse[-2][1]
    chg = round(last - prev, 2)
    # разворот вверх из минуса
    if last > 0 and prev <= 0:
        tone, zone = "bull", "turn_up"
        action = (
            "Опережающий сигнал оживления спроса (на 6–9 мес.): фокус на банки, "
            "девелоперов и ритейл."
        )
    elif last < 0 and (prev >= 0 or last < prev):
        tone, zone = "bear", "cooling"
        action = "Кредитное охлаждение: давление на циклический бизнес."
    elif last > 0.5:
        tone, zone = "bull", "accel"
        action = (
            f"Кредитный импульс положительный ({last:+.1f} п.п.) — поддержка спроса "
            "в банках/ритейле/девелопменте."
        )
    else:
        tone, zone = "neutral", "flat"
        action = f"Импульс около нуля ({last:+.1f} п.п.) — нет ясного разгона или сжатия кредита."
    bars = [
        {
            "d": d,
            "v": round(v, 2),
            "tone": "bull" if v > 0.3 else ("bear" if v < -0.3 else "neutral"),
        }
        for d, v in impulse
    ]
    return {
        "id": "credit_impulse",
        "title": "Кредитный импульс РФ",
        "subtitle": "Δ YoY портфеля",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 2),
        "unit": "п.п.",
        "chg_1m": chg,
        "action": action,
        "detail": f"Ускорение годового темпа прироста кредитования. {source_note}",
        "chart": {"kind": "bars_zero", "bars": bars, "zero": 0},
    }


def indicator_dollarization(levels: list[dict[str, Any]]) -> dict[str, Any]:
    series = [(r["month"], float(r["fx_share"])) for r in levels if r.get("fx_share") is not None]
    series = tail_n(series, 24)
    if len(series) < 6:
        return {
            "id": "dollarization",
            "title": "Доля валюты в сбережениях",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет ряда М2 / M2X от ЦБ.",
            "chart": {"kind": "line_zero", "series": []},
        }
    last = series[-1][1]
    chg = month_chg(series, approx_days=28)
    # «резкий рост» ≈ +0.5 п.п. за месяц или устойчивый рост 3м
    chg3 = None
    if len(series) >= 4:
        chg3 = round(series[-1][1] - series[-4][1], 2)
    if (chg is not None and chg >= 0.5) or (chg3 is not None and chg3 >= 1.0):
        tone, zone = "bear", "fx_demand"
        action = "Повышенный спрос на валюту (давление на рубль)."
    elif (chg is not None and chg <= -0.3) or (chg3 is not None and chg3 <= -0.8):
        tone, zone = "bull", "rub_inflow"
        action = "Переток сбережений в рублёвые вклады и ОФЗ (поддержка рубля)."
    else:
        tone, zone = "neutral", "stable"
        action = (
            f"Доля валюты в M2X стабильна (~{last:.1f}%) — без резкого сдвига долларизации."
        )
    return {
        "id": "dollarization",
        "title": "Индикатор долларизации сбережений",
        "subtitle": "(M2X − M2) / M2X",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 2),
        "unit": "%",
        "chg_1m": chg,
        "action": action,
        "detail": "Валютная составляющая широкой денежной массы M2X.",
        "chart": {
            "kind": "area_line",
            "label": "доля FX в M2X",
            "series": pack_xy(series, digits=2),
        },
    }


def summary_verdict(indicators: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [i for i in indicators if i.get("ok")]
    bull = sum(1 for i in ok if i.get("tone") == "bull")
    bear = sum(1 for i in ok if i.get("tone") == "bear")
    total = len(ok)
    if total == 0:
        return {
            "bullish": 0,
            "bearish": 0,
            "total": 0,
            "title": "Нет данных",
            "text": "Макро-пульс недоступен (soft-fail).",
            "tone": "na",
        }
    if bull >= 3 and bull > bear:
        title = f"{bull} из {total} поддерживающих — риск-он"
        text = "Макро-пульс скорее за риск: можно наращивать циклику и дюрацию точечно."
        tone = "bull"
    elif bear >= 3 and bear > bull:
        title = f"{bear} из {total} давящих — осторожность"
        text = "Макро-пульс в защитном режиме: кэш/флоатеры, фильтр покупок."
        tone = "bear"
    else:
        title = f"{bull}↑ / {bear}↓ из {total} — смешанно"
        text = "Сигналы Макро-пульса разнонаправленны — держите сбалансированный профиль."
        tone = "neutral"
    return {
        "bullish": bull,
        "bearish": bear,
        "total": total,
        "title": title,
        "text": text,
        "tone": tone,
    }


def build_macro_pulse_payload() -> dict[str, Any]:
    as_of = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    errors: list[str] = []
    sources: dict[str, str] = {}

    kbd1 = kbd_1y_series()
    rusfar = load_index_series("RUSFAR")
    sources["kbd_1y"] = f"ofz_curve/ofz_daily n={len(kbd1)}"
    sources["rusfar"] = f"indices n={len(rusfar)}"

    real = linker_real_yield_series()
    dur = linker_duration_days_latest()
    nominal = nominal_ytm_for_duration(dur)
    sources["linkers"] = f"ofz_daily {','.join(LINKER_SECIDS)} n={len(real)}"
    sources["nominal"] = f"matched duration≈{None if dur is None else round(dur / 365.25, 1)}y n={len(nominal)}"

    brent = brent_rub_series()
    sources["brent_rub"] = f"BR×USDRUBF n={len(brent)}"

    corp: list[tuple[str, float]] = []
    retail: list[tuple[str, float]] = []
    try:
        corp = fetch_corp_debt_levels()
        sources["credit_corp"] = CORP_DEBT_XLSX
    except Exception as exc:  # noqa: BLE001
        errors.append(f"corp_debt: {exc}")
    try:
        retail = fetch_retail_debt_levels(months=28)
        sources["credit_retail"] = f"CBR 01_22 n={len(retail)}"
    except Exception as exc:  # noqa: BLE001
        errors.append(f"retail_debt: {exc}")
    credit_levels = merge_credit_levels(corp, retail)
    if corp and retail:
        credit_note = "Корп. + розница (ЦБ)."
    elif corp:
        credit_note = "В основном корп. портфель (розница soft-fail)."
    else:
        credit_note = "Розница / частичный ряд."

    m2x_levels: list[dict[str, Any]] = []
    try:
        m2x_levels = fetch_m2_m2x_levels()
        sources["m2_m2x"] = M2_XLSX
    except Exception as exc:  # noqa: BLE001
        errors.append(f"m2x: {exc}")

    indicators = [
        indicator_rate_expectations(kbd1, rusfar),
        indicator_breakeven(real, nominal),
        indicator_brent_rub(brent),
        indicator_credit_impulse(credit_levels, source_note=credit_note),
        indicator_dollarization(m2x_levels),
    ]
    verdict = summary_verdict(indicators)
    ok = any(i.get("ok") for i in indicators)

    return {
        "ok": ok,
        "as_of": as_of,
        "indicators": indicators,
        "verdict": verdict,
        "inputs": {
            "kbd_1y_n": len(kbd1),
            "rusfar_n": len(rusfar),
            "linker_n": len(real),
            "nominal_n": len(nominal),
            "brent_n": len(brent),
            "corp_n": len(corp),
            "retail_n": len(retail),
            "m2x_n": len(m2x_levels),
            "linker_dur_y": None if dur is None else round(dur / 365.25, 2),
        },
        "sources": sources,
        "errors": errors,
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
        "note": (
            "Макро-пульс РФ: ожидания ставки (КБД1Y−RUSFAR), breakeven ОФЗ-ИН, Brent₽, "
            "кредитный импульс ЦБ, долларизация (M2X−M2)/M2X."
        ),
    }


def build_macro_pulse_soft() -> dict[str, Any]:
    try:
        payload = build_macro_pulse_payload()
    except Exception as exc:  # noqa: BLE001
        cached = load_cache()
        if cached and cached.get("ok"):
            cached = dict(cached)
            cached["stale"] = True
            cached["note"] = f"soft-fail ({exc}); показан кэш {cached.get('as_of') or ''}"
            return cached
        return {
            "ok": False,
            "as_of": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z"),
            "indicators": [],
            "verdict": {
                "bullish": 0,
                "bearish": 0,
                "total": 0,
                "title": "Нет данных",
                "text": str(exc),
                "tone": "na",
            },
            "errors": [str(exc)],
            "note": f"soft-fail: {exc}",
        }
    if not payload.get("ok"):
        cached = load_cache()
        if cached and cached.get("ok") and not any(
            i.get("ok") for i in payload.get("indicators") or []
        ):
            cached = dict(cached)
            cached["stale"] = True
            cached["note"] = "частичный soft-fail; показан предыдущий кэш"
            return cached
    return payload


def main() -> None:
    payload = build_macro_pulse_soft()
    path = write_cache(payload)
    v = payload.get("verdict") or {}
    print(
        "ok",
        payload.get("ok"),
        "as_of",
        payload.get("as_of"),
        "bull/bear",
        f"{v.get('bullish')}/{v.get('bearish')}",
        "of",
        v.get("total"),
        "→",
        path,
    )
    for ind in payload.get("indicators") or []:
        print(
            ind.get("id"),
            "ok=",
            ind.get("ok"),
            "val=",
            ind.get("value"),
            "zone=",
            ind.get("zone"),
            "→",
            (ind.get("action") or "")[:90],
        )
    if payload.get("errors"):
        print("errors:", "; ".join(payload["errors"][:5]))


if __name__ == "__main__":
    main()
