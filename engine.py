"""Rules-based scoring, gold ranges, backtest. No network access here."""
import math, statistics

def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))

def scale(x, bad, good):
    """Map x linearly so that bad -> 0 and good -> 100."""
    return clamp((x - bad) / (good - bad) * 100)

def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None

def num(x):
    return x if isinstance(x, (int, float)) and math.isfinite(x) else None

def ret(closes, days):
    return closes[-1] / closes[-days - 1] - 1 if len(closes) > days else None

POSITIVE = "surge surges beat beats record upgrade upgrades wins rally rallies jumps soars growth approval raises".split()
NEGATIVE = "fall falls miss misses downgrade downgrades probe fraud slump plunge plunges drop drops lawsuit ban cuts recall".split()

def news_score(headlines):
    pos = neg = 0
    for h in headlines:
        words = {w.strip(".,:;!?'\"()").lower() for w in h.split()}
        pos += bool(words & set(POSITIVE))
        neg += bool(words & set(NEGATIVE))
    if pos + neg < 3:
        return None  # too little signal to score
    return 50 + 50 * (pos - neg) / (pos + neg)

def factors(stock, fund, closes, headlines, financial):
    pes = [num(fund.get(k)) for k in ("trailingPE", "forwardPE")]
    valuation = mean([scale(p, 60, 10) if p > 0 else 0 for p in pes if p is not None])
    growth = mean([scale(g, -0.10, 0.30) if g is not None else None
                   for g in (num(fund.get("revenueGrowth")), num(fund.get("earningsGrowth")))])
    roe, de = num(fund.get("returnOnEquity")), num(fund.get("debtToEquity"))
    quality = mean([None if roe is None else scale(roe, 0.0, 0.25),
                    None if de is None or financial else scale(de, 200, 0)])
    r6, r12 = ret(closes, 126), ret(closes, 252)
    momentum = mean([None if r6 is None else scale(r6, -0.25, 0.35),
                     None if r12 is None else scale(r12, -0.30, 0.50)])
    return {"valuation": valuation, "growth": growth, "quality": quality, "momentum": momentum,
            "news": news_score(headlines), "macro": stock.get("macro")}

def score(f, weights):
    """Weighted mean of available factors, pulled toward 50 when data is missing."""
    have = {k: w for k, w in weights.items() if f.get(k) is not None}
    total = sum(have.values())
    if not total:
        return None, 0
    raw = sum(f[k] * w for k, w in have.items()) / total
    coverage = total / sum(weights.values())
    return round(50 + (raw - 50) * coverage), round(coverage * 100)

def annual_vol(closes):
    moves = [math.log(b / a) for a, b in zip(closes[-253:], closes[-252:]) if a > 0 and b > 0]
    return statistics.stdev(moves) * math.sqrt(252) if len(moves) > 30 else None

def gold_ranges(price, closes, months=6):
    """Statistical range, not a prediction: zero-drift base, about 10th to 90th percentile."""
    vol = annual_vol(closes)
    if vol is None:
        return []
    out = []
    for m in range(1, months + 1):
        w = 1.2816 * vol * math.sqrt(m / 12)
        out.append({"month": m, "low": price * math.exp(-w), "base": price, "high": price * math.exp(w)})
    return out

def india_gold(usd_oz, usdinr, duty_pct, gst_pct):
    """Estimated landed price in INR per 10 g (24K), before local premium and making charges."""
    return usd_oz * usdinr / 31.1034768 * 10 * (1 + duty_pct / 100) * (1 + gst_pct / 100)

def backtest(series, bench, top=5, lookback=6, cost=0.002):
    """Monthly momentum-only test. series/bench: {'YYYY-MM': month-end close}."""
    months = sorted(bench)
    strat = base = 1.0
    n = wins = 0
    for i in range(lookback, len(months) - 1):
        past, now, nxt = months[i - lookback], months[i], months[i + 1]
        ranked = sorted((s[now] / s[past] - 1, k) for k, s in series.items() if past in s and now in s)
        picks = [k for _, k in ranked[::-1][:top] if nxt in series[k]]
        if not picks:
            continue
        r = sum(series[k][nxt] / series[k][now] - 1 for k in picks) / len(picks) - cost
        b = bench[nxt] / bench[now] - 1
        strat *= 1 + r
        base *= 1 + b
        n += 1
        wins += r > b
    if not n:
        return None
    return {"months": n, "strategy_pct": (strat - 1) * 100, "benchmark_pct": (base - 1) * 100,
            "months_beating_pct": wins / n * 100}
