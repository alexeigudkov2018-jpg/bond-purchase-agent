"""Автоматические пояснения хаба «ширина + настроение» (стиль DecisionPoint)."""
from __future__ import annotations

from typing import Any


def _bullet(level: str, text: str) -> dict[str, str]:
    return {"level": level, "text": text}


def _rvi_readings(hist: list[dict[str, Any]]) -> list[dict[str, str]]:
    if len(hist) < 25:
        return [_bullet("neutral", "Мало истории RVI для развёрнутого разбора.")]
    last = hist[-1]
    prev = hist[-2]
    out: list[dict[str, str]] = []
    rvi = float(last.get("rvi") or 0)
    sma = float(last.get("sma20") or rvi)
    bb_u = float(last.get("bb_upper") or sma)
    bb_l = float(last.get("bb_lower") or sma)
    imoex = float(last.get("imoex") or 0)

    if rvi <= bb_l + (bb_u - bb_l) * 0.05:
        out.append(
            _bullet(
                "warn",
                "RVI у нижней полосы Боллинджера — самоуспокоение (низкий страх). "
                "Контрцикл: на вершинах IMOEX часто предшествует коррекция.",
            )
        )
    elif rvi >= bb_u - (bb_u - bb_l) * 0.05:
        out.append(
            _bullet(
                "ok",
                "RVI у верхней полосы Боллинджера — страх на рынке. "
                "Контрцикл: ищите согласование с слабым BPI и дном ширины.",
            )
        )
    else:
        out.append(
            _bullet(
                "neutral",
                f"RVI {rvi:.2f} между полосами BB — нет кульминации страха или эйфории по волатильности.",
            )
        )

    prev_rvi = float(prev.get("rvi") or rvi)
    prev_sma = float(prev.get("sma20") or sma)
    if prev_rvi >= prev_sma and rvi < sma:
        out.append(
            _bullet(
                "warn",
                "RVI развернулся ниже SMA(20) — внутренняя слабость (как VIX ниже средней у DecisionPoint).",
            )
        )
    elif rvi > sma and prev_rvi <= prev_sma:
        out.append(
            _bullet("neutral", "RVI вернулся выше SMA(20) — страх/волатильность чуть подросли.")
        )

    # IMOEX vs RVI 20 сессий
    if len(hist) >= 21:
        imoex_old = float(hist[-21].get("imoex") or imoex)
        rvi_old = float(hist[-21].get("rvi") or rvi)
        if imoex > imoex_old * 1.02 and rvi < rvi_old * 0.92:
            out.append(
                _bullet(
                    "warn",
                    "IMOEX выше, чем 20 сессий назад, при более низком RVI — "
                    "дивергенция «цена вверх, страх вниз» (риск самоуспокоения).",
                )
            )
        if imoex < imoex_old * 0.97 and rvi > rvi_old * 1.08:
            out.append(
                _bullet(
                    "ok",
                    "IMOEX слабее, RVI выше — страх вырос; контрцикл: зона внимания к дну ширины/BPI.",
                )
            )

    out.append(
        _bullet(
            "hint",
            "На графике RVI перевёрнут: вверху панели — низкий страх, внизу — высокий.",
        )
    )
    return out


def _position_readings(s: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    aaii = s.get("aaii") or {}
    naaim = s.get("naaim") or {}
    a_val = aaii.get("value")
    n_val = naaim.get("value")
    a_zone = (aaii.get("zone") or {}).get("id") or ""
    n_zone = (naaim.get("zone") or {}).get("id") or ""

    if a_zone == "euphoria":
        out.append(
            _bullet(
                "warn",
                "AAII-РФ (физики) в эйфории >75% лонгов — контрциклический перегрев розницы во фьючах.",
            )
        )
    elif a_zone == "pessimism":
        out.append(
            _bullet(
                "ok",
                "AAII-РФ <35% лонгов — пессимизм физиков; контрцикл: часто ближе к зонам разворота вверх.",
            )
        )
    else:
        out.append(
            _bullet(
                "neutral",
                f"Физики нейтральны ({a_val:.1f}% лонгов) — нет опросного экстремума AAII-РФ."
                if a_val is not None
                else "Нет среза AAII-РФ.",
            )
        )

    if n_zone == "low":
        out.append(
            _bullet(
                "warn",
                "NAAIM-РФ низкий — юрлица и фонды держат скромную экспозицию (аналог осторожных управляющих).",
            )
        )
    elif n_zone == "high":
        out.append(
            _bullet(
                "neutral",
                "NAAIM-РФ высокий — институционалы «в рынке»; следи за слабым BPI на вершине IMOEX.",
            )
        )
    else:
        out.append(
            _bullet(
                "neutral",
                f"NAAIM-РФ {n_val:.1f} — между порогами 40/80."
                if n_val is not None
                else "Нет NAAIM-РФ.",
            )
        )

    hist = s.get("history") or []
    if len(hist) >= 15:
        tail = hist[-15:]
        imoex0 = float(tail[0].get("imoex") or 0)
        imoex1 = float(tail[-1].get("imoex") or 0)
        n0 = float(tail[0].get("naaim") or 0)
        n1 = float(tail[-1].get("naaim") or 0)
        if imoex1 > imoex0 * 1.015 and n1 < n0 - 5:
            out.append(
                _bullet(
                    "warn",
                    "За ~3 недели IMOEX вырос, а NAAIM-РФ снизился — отток «умных денег» при росте цены.",
                )
            )
        a0 = float(tail[0].get("aaii") or 0)
        a1 = float(tail[-1].get("aaii") or 0)
        if imoex1 > imoex0 * 1.02 and a1 > a0 + 8:
            out.append(
                _bullet(
                    "warn",
                    "Рост IMOEX сопровождается ростом лонгов физиков — «толпа догоняет».",
                )
            )

    fund = s.get("naaim") or {}
    fr = fund.get("fund_ratio")
    if fr is not None and float(fr) < 0.03:
        out.append(
            _bullet(
                "warn",
                "Оборот индексных БПИФов к LQDT низкий — деньги в кэше (rydex-like сигнал осторожности).",
            )
        )
    return out


def _breadth_readings(bp: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if not bp or not bp.get("market"):
        return [_bullet("neutral", "Нет данных BPI.")]
    m = bp["market"]
    bpi = float(m.get("bpi") or 0)
    regime = m.get("regime_title") or m.get("regime") or ""
    out.append(
        _bullet(
            "warn" if bpi < 50 else "ok",
            f"BPI рынка {bpi:.1f}% — {regime}. "
            + (
                "Участие широкого рынка слабое (<50%)."
                if bpi < 50
                else "Большинство имён в buy по P&F — ширина за быков."
            ),
        )
    )
    if bpi < 30:
        out.append(_bullet("ok", "BPI <30% — зона перепроданности ширины; контрцикл: искать стабилизацию цены."))
    elif bpi > 70:
        out.append(_bullet("warn", "BPI >70% — перекупленность ширины; контрцикл: риск коррекции участия."))

    v = bp.get("verdict") or {}
    divs = v.get("divergences") or []
    for d in divs[:2]:
        out.append(_bullet("warn", f"Дивергенция {d.get('id', '')}: {d.get('text') or d.get('title') or ''}".strip()))

    sectors_strong = [
        s.get("id")
        for s in (bp.get("sectors") or [])
        if s.get("bpi") is not None and float(s["bpi"]) >= 60
    ][:4]
    sectors_weak = [
        s.get("id")
        for s in (bp.get("sectors") or [])
        if s.get("bpi") is not None and float(s["bpi"]) <= 30
    ][:4]
    if sectors_strong:
        out.append(_bullet("neutral", "Сильнее BPI: " + ", ".join(str(x) for x in sectors_strong) + "."))
    if sectors_weak:
        out.append(_bullet("neutral", "Слабее BPI: " + ", ".join(str(x) for x in sectors_weak) + "."))
    return out


def build_sentiment_brief(
    *,
    bullish_percent: dict[str, Any] | None,
    futoi: dict[str, Any] | None,
    rvi_pack: dict[str, Any] | None,
) -> dict[str, Any]:
    bp = bullish_percent or {}
    fut = futoi if futoi and futoi.get("ok") else {}
    rvi = rvi_pack if rvi_pack and rvi_pack.get("ok") else {}
    hist_rvi = rvi.get("history") or []
    hist_fut = fut.get("history") or []

    breadth = _breadth_readings(bp)
    position = _position_readings(fut) if fut else [_bullet("neutral", "Нет futoiSentiment.")]
    fear = _rvi_readings(hist_rvi) if hist_rvi else [_bullet("neutral", "Нет истории RVI.")]

    # Сводный заголовок
    title = "Ширина и настроение · IMOEX"
    code = "mixed"
    summary_parts: list[str] = []

    m = bp.get("market") or {}
    bpi = m.get("bpi")
    if bpi is not None and float(bpi) < 50:
        code = "caution"
        title = "Ширина слабая · смешанное позиционирование"
        summary_parts.append(f"BPI {float(bpi):.1f}% — медвежий контроль ширины")

    na = (fut.get("naaim") or {}).get("zone") or {}
    if na.get("id") == "low":
        code = "caution"
        summary_parts.append("институционалы осторожны (NAAIM-РФ)")

    aa = (fut.get("aaii") or {}).get("zone") or {}
    if aa.get("id") == "euphoria":
        code = "caution"
        summary_parts.append("эйфория физиков (AAII-РФ)")

    if rvi.get("zone") == "complacency":
        summary_parts.append("RVI: самоуспокоение")
    elif rvi.get("zone") == "fear":
        summary_parts.append("RVI: страх")

    summary = (
        " · ".join(summary_parts)
        if summary_parts
        else "Экстремумов настроения нет; читайте панели по вкладкам."
    )

    watch = (
        "Сначала ширина (BPI), затем позиционирование (физики/юрики), затем страх (RVI). "
        "Кульминация оптимизма по нескольким панелям — контрцикл к коррекции; кульминация страха — к поиску дна."
    )

    return {
        "ok": True,
        "as_of": bp.get("as_of") or fut.get("as_of") or rvi.get("as_of") or "",
        "composite": {
            "code": code,
            "title": title,
            "summary": summary,
            "watch": watch,
        },
        "panels": {
            "breadth": {
                "label": "BPI · ширина (P&F)",
                "dp_ref": "Аналог NH-NL / Bullish % DecisionPoint",
                "bullets": breadth,
            },
            "position": {
                "label": "Позиционирование",
                "dp_ref": "AAII · NAAIM · Rydex (ФОРТС / LQDT)",
                "bullets": position,
            },
            "fear": {
                "label": "Страх · RVI",
                "dp_ref": "Перевёрнутый VIX + BB(20,2)",
                "bullets": fear,
            },
        },
        "history_span": {
            "rvi": len(hist_rvi),
            "futoi": len(hist_fut),
        },
    }