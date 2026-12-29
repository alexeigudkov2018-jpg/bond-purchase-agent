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
    divs = s.get("divergences") or []
    for d in divs[:2]:
        kind = d.get("kind") or ""
        d1 = d.get("date1") or ""
        d2 = d.get("date2") or ""
        if kind == "bear":
            out.append(
                _bullet(
                    "warn",
                    f"Дивергенция smart/dumb (медвежья): физики выше на {d2}, юрики ниже — относительно {d1}.",
                )
            )
        elif kind == "bull":
            out.append(
                _bullet(
                    "ok",
                    f"Дивергенция smart/dumb (бычья): физики ниже на {d2}, юрики выше — относительно {d1}.",
                )
            )
    return out


def _ad_readings(ad: dict[str, Any], bp: dict[str, Any] | None) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    hist = ad.get("history") or []
    if not hist:
        return [_bullet("neutral", "Нет MOEX A/D.")]
    out.append(
        _bullet(
            "neutral",
            f"MOEX A/D — кумулятив по {ad.get('universe', '—')} акциям терминала. "
            "Как у Zweig/DecisionPoint: смотреть дивергенции с IMOEX.",
        )
    )
    net = ad.get("last_net")
    if net is not None:
        if net > 80:
            out.append(_bullet("ok", f"Последняя сессия: чистый +{net} (adv−dec) — широкий подъём участия."))
        elif net < -80:
            out.append(_bullet("warn", f"Последняя сессия: чистый {net} — широкое давление."))
    if len(hist) >= 21:
        a0, a1 = hist[-21], hist[-1]
        ix0, ix1 = float(a0.get("imoex") or 0), float(a1.get("imoex") or 0)
        ad0, ad1 = float(a0.get("ad") or 0), float(a1.get("ad") or 0)
        if ix1 > ix0 * 1.02 and ad1 < ad0 - 50:
            out.append(
                _bullet(
                    "warn",
                    "IMOEX выше, линия A/D ниже (~20 сессий) — негативная дивергенция ширины с ценой.",
                )
            )
        if ix1 < ix0 * 0.97 and ad1 > ad0 + 50:
            out.append(
                _bullet(
                    "ok",
                    "IMOEX слабее, A/D растёт — позитивная дивергенция (накопление участия).",
                )
            )
    m = (bp or {}).get("market") or {}
    bpi = m.get("bpi")
    if bpi is not None and float(bpi) < 45 and len(hist) >= 2 and float(hist[-1].get("ad") or 0) > float(hist[-21].get("ad") or 0):
        out.append(
            _bullet(
                "hint",
                "BPI слабый, но A/D ползёт вверх — «узкая» ширина по P&F vs широкий поток акций (сверять оба).",
            )
        )
    return out


def _pcr_readings(pcr: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    hist = pcr.get("history") or []
    if not hist:
        return [_bullet("neutral", "Нет PCR IMOEX.")]
    last = hist[-1]
    val = last.get("pcr")
    win = pcr.get("win") or 10
    lo = float(pcr.get("pcr_lo") or 0.8)
    hi = float(pcr.get("pcr_hi") or 1.2)
    src = (pcr.get("source") or "").strip()
    if src == "mix_options":
        out.append(
            _bullet(
                "neutral",
                f"PCR({win}) по объёму опционов MIX (Put/Call) — аналог 10-DMA Put/Call DecisionPoint.",
            )
        )
    else:
        out.append(
            _bullet(
                "neutral",
                f"PCR({win}) прокси по свечам IMOEX — запасной режим, пока не набрана история MIX.",
            )
        )
    if val is not None:
        pv = float(val)
        if pv > hi:
            out.append(
                _bullet(
                    "ok",
                    f"PCR {pv:.2f} > {hi} — Put-перевес; контрцикл: чаще ближе к страху/развороту вверх.",
                )
            )
        elif pv < lo:
            out.append(
                _bullet(
                    "warn",
                    f"PCR {pv:.2f} < {lo} — Call-перевес; контрцикл: самоуспокоение, риск коррекции.",
                )
            )
        else:
            out.append(_bullet("neutral", f"PCR {pv:.2f} около 1 — нет перекоса Put/Call."))
    if len(hist) >= 15:
        i0, i1 = hist[-15], hist[-1]
        p0, p1 = float(i0.get("imoex") or 0), float(i1.get("imoex") or 0)
        c0, c1 = float(i0.get("pcr") or 1), float(i1.get("pcr") or 1)
        if p1 > p0 * 1.02 and c1 < c0 * 0.9:
            out.append(
                _bullet("warn", "Рост IMOEX при падающем PCR — «покупки без страха» (эйфория потока).")
            )
        if p1 < p0 * 0.97 and c1 > c0 * 1.1:
            out.append(
                _bullet("ok", "Падение IMOEX при растущем PCR — страх в потоке, контрцикл к дну.")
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
    ad_pack: dict[str, Any] | None = None,
    pcr_pack: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bp = bullish_percent or {}
    fut = futoi if futoi and futoi.get("ok") else {}
    rvi = rvi_pack if rvi_pack and rvi_pack.get("ok") else {}
    ad = ad_pack if ad_pack and ad_pack.get("ok") else {}
    pcr = pcr_pack if pcr_pack and pcr_pack.get("ok") else {}
    hist_rvi = rvi.get("history") or []
    hist_fut = fut.get("history") or []

    breadth = _breadth_readings(bp) + (_ad_readings(ad, bp) if ad else [])
    position = _position_readings(fut) if fut else [_bullet("neutral", "Нет futoiSentiment.")]
    fear = _rvi_readings(hist_rvi) if hist_rvi else [_bullet("neutral", "Нет истории RVI.")]
    options = _pcr_readings(pcr) if pcr else [_bullet("neutral", "Нет PCR.")]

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

    if pcr.get("zone") == "put_heavy":
        summary_parts.append("PCR: Put-перевес")
    elif pcr.get("zone") == "call_heavy":
        code = "caution"
        summary_parts.append("PCR: Call-перевес")

    summary = (
        " · ".join(summary_parts)
        if summary_parts
        else "Экстремумов настроения нет; читайте панели по вкладкам."
    )

    watch = (
        "Стек Swenlin: BPI + A/D → AAII/NAAIM (+ Rydex) → RVI → PCR(10). "
        "Кульминация оптимизма на нескольких панелях — контрцикл к коррекции; кульминация страха — к поиску дна."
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
            "pcr": {
                "label": "Опционы MIX · PCR(10)",
                "dp_ref": "CBOE Put/Call 10-day MA (MOEX MIX / ROPD)",
                "bullets": options,
            },
        },
        "history_span": {
            "rvi": len(hist_rvi),
            "futoi": len(hist_fut),
            "ad": len(ad.get("history") or []),
            "pcr": len(pcr.get("history") or []),
        },
    }