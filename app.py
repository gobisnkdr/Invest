#!/usr/bin/env python3
"""Personal investment research dashboard. Run: python app.py   (--demo for made-up sample data)"""
import argparse, csv, json, math, random, threading, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import partial
from zoneinfo import ZoneInfo
import engine

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
STATE = {"status": "Starting. First refresh can take a few minutes.", "stocks": [], "errors": []}
LOCK = threading.Lock()
WAKE = threading.Event()

class Live:
    def __init__(self):
        import yfinance
        self.yf = yfinance
    def history(self, symbol):
        h = self.yf.Ticker(symbol).history(period="5y", auto_adjust=True)["Close"].dropna()
        if h.empty:
            raise ValueError("no price data")
        return [(d.strftime("%Y-%m-%d"), float(v)) for d, v in h.items()]
    def fundamentals(self, symbol):
        return self.yf.Ticker(symbol).info
    def news(self, query, market):
        loc = "hl=en-IN&gl=IN&ceid=IN:en" if market == "IN" else "hl=en-US&gl=US&ceid=US:en"
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query + ' when:7d')}&{loc}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
        return [{"title": i.findtext("title", ""), "link": i.findtext("link", ""),
                 "date": i.findtext("pubDate", "")} for i in root.findall(".//item")[:12]]

class Demo:
    """Random but repeatable data, for trying the screens only."""
    BASE = {"GC=F": 3000, "USDINR=X": 90}
    def history(self, symbol):
        rnd = random.Random(symbol)
        price, out, day = self.BASE.get(symbol, rnd.uniform(100, 2000)), [], datetime(2022, 1, 3)
        vol = 0.002 if symbol == "USDINR=X" else 0.012
        while len(out) < 1200:
            if day.weekday() < 5:
                price *= math.exp(rnd.gauss(0.0002, vol))
                out.append((day.strftime("%Y-%m-%d"), price))
            day += timedelta(days=1)
        return out
    def fundamentals(self, symbol):
        r = random.Random(symbol + "f")
        return {"trailingPE": r.uniform(12, 50), "forwardPE": r.uniform(10, 40),
                "revenueGrowth": r.uniform(-.05, .35), "earningsGrowth": r.uniform(-.1, .4),
                "returnOnEquity": r.uniform(.05, .3), "debtToEquity": r.uniform(0, 150)}
    def news(self, query, market):
        return [{"title": f"SAMPLE headline: {query} {w}", "link": "", "date": ""}
                for w in ("growth", "wins order", "shares fall", "record quarter")]

class Cache:
    def __init__(self):
        self.d = {}
    def get(self, key, ttl_min, fn, errors):
        old = self.d.get(key)
        if old and time.time() - old[0] < ttl_min * 60:
            return old[1], old[2]
        try:
            value = fn()
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.d[key] = (time.time(), value, stamp)
            return value, stamp
        except Exception as e:  # one failed source must not stop the refresh
            errors.append(f"{key}: {type(e).__name__}: {e}"[:160])
            return (old[1], old[2]) if old else (None, None)

def market_open(market):
    tz, a, b = ("Asia/Kolkata", 555, 930) if market == "IN" else ("America/New_York", 570, 960)
    now = datetime.now(ZoneInfo(tz))
    return now.weekday() < 5 and a <= now.hour * 60 + now.minute <= b

def log_picks(path, stocks, bench):
    """Append today's top picks once per day, so results can be checked later."""
    today = datetime.now().strftime("%Y-%m-%d")
    rows = list(csv.DictReader(path.open())) if path.exists() else []
    done = {(r["date"], r["symbol"]) for r in rows}
    done_markets = {(r["date"], r["market"]) for r in rows}
    new = [{"date": today, "market": s["market"], "symbol": s["symbol"], "score": s["score"],
            "price": s["price"], "bench": bench[s["market"]]}
           for s in stocks if s["top"] and bench.get(s["market"])
           and (today, s["market"]) not in done_markets and (today, s["symbol"]) not in done]
    if new:
        with path.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(new[0]))
            if not rows:
                w.writeheader()
            w.writerows(new)
    return rows + new

def track_record(rows, prices, bench, min_days=30):
    now, results = datetime.now(), []
    for r in rows:
        age = (now - datetime.strptime(r["date"], "%Y-%m-%d")).days
        p, b = prices.get(r["symbol"]), bench.get(r["market"])
        if age >= min_days and p and b:
            results.append((p / float(r["price"]) - 1) - (b / float(r["bench"]) - 1))
    return {"logged": len(rows), "matured": len(results),
            "beat_pct": 100 * sum(x > 0 for x in results) / len(results) if results else None,
            "avg_excess_pct": 100 * sum(results) / len(results) if results else None}

def month_ends(history):
    this_month = datetime.now().strftime("%Y-%m")
    return {d[:7]: v for d, v in history if d[:7] < this_month}  # complete months only

def refresh(src, cache, demo):
    errors, mins = [], CFG["refresh_minutes"]
    ttl = {m: mins["prices_market_open" if market_open(m) else "prices_market_closed"] for m in ("IN", "US")}
    hist = lambda sym, t: cache.get("price " + sym, t, lambda: src.history(sym), errors)
    bench_h = {m: hist(s, ttl[m])[0] for m, s in CFG["benchmarks"].items()}
    stocks, monthly = [], {"IN": {}, "US": {}}
    for u in CFG["universe"]:
        sym, m = u["s"], u["m"]
        h, stamp = hist(sym, ttl[m])
        if not h:
            continue
        fund = cache.get("fundamentals " + sym, mins["fundamentals"], lambda: src.fundamentals(sym), errors)[0] or {}
        news = cache.get("news " + sym, mins["news"], lambda: src.news(u["n"] + " stock", m), errors)[0] or []
        closes = [v for _, v in h]
        f = engine.factors(u, fund, closes, [n["title"] for n in news], u["sec"] in CFG["financial_sectors"])
        total, coverage = engine.score(f, CFG["weights"])
        monthly[m][sym] = month_ends(h)
        stocks.append({"symbol": sym, "name": u["n"], "market": m, "sector": u["sec"], "price": closes[-1],
                       "price_date": h[-1][0], "fetched": stamp, "day_pct": (engine.ret(closes, 1) or 0) * 100,
                       "r6": engine.ret(closes, 126), "r12": engine.ret(closes, 252),
                       "vol": engine.annual_vol(closes), "score": total, "coverage": coverage, "factors": f,
                       "fund": {k: engine.num(fund.get(k)) for k in
                                ("trailingPE", "forwardPE", "revenueGrowth", "earningsGrowth",
                                 "returnOnEquity", "debtToEquity")},
                       "note": u.get("note"), "risk": u.get("risk"), "news": news[:5], "top": False})
    stocks.sort(key=lambda s: -(s["score"] or 0))
    for m in ("IN", "US"):
        for s in [s for s in stocks if s["market"] == m][:CFG["top_n"]]:
            s["top"] = True

    gold = None
    g, g_time = hist("GC=F", ttl["US"])
    fx, _ = hist("USDINR=X", ttl["IN"])
    if g and fx:
        cfg = CFG["gold"]
        usd, rate = g[-1][1], fx[-1][1]
        # rupee history: pair each gold close with the latest FX close on or before that date
        inr, j = [], 0
        for d, v in g:
            while j + 1 < len(fx) and fx[j + 1][0] <= d:
                j += 1
            if fx[j][0] <= d:
                inr.append(engine.india_gold(v, fx[j][1], cfg["import_duty_pct"], cfg["gst_pct"]))
        now_inr = engine.india_gold(usd, rate, cfg["import_duty_pct"], cfg["gst_pct"])
        gold = {"usd": usd, "usdinr": rate, "inr": now_inr, "date": g[-1][0], "fetched": g_time,
                "usd_range": engine.gold_ranges(usd, [v for _, v in g]),
                "inr_range": engine.gold_ranges(now_inr, inr), **cfg}

    bench_now = {m: h[-1][1] for m, h in bench_h.items() if h}
    DATA.mkdir(exist_ok=True)
    rows = log_picks(DATA / ("picks_demo.csv" if demo else "picks_log.csv"), stocks, bench_now)
    tests = {m: engine.backtest(monthly[m], month_ends(bench_h[m])) if bench_h[m] else None for m in monthly}
    general = {m: cache.get("news market " + m, mins["news"], lambda: src.news(q, m), errors)[0] or []
               for m, q in (("IN", "RBI inflation Indian economy markets"), ("US", "Federal Reserve inflation US economy markets"))}
    return {"status": "ok" if stocks else "No data received. Check your internet connection.",
            "demo": demo, "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "stocks": stocks, "gold": gold, "backtest": tests, "macro_news": general,
            "macro_note": CFG["macro_note"], "weights": CFG["weights"],
            "record": track_record(rows, {s["symbol"]: s["price"] for s in stocks}, bench_now),
            "errors": errors[:20]}

def worker(src, demo):
    global STATE
    cache = Cache()
    while True:
        try:
            new = refresh(src, cache, demo)
        except Exception as e:
            new = {**STATE, "status": f"Refresh failed: {e}"}
        with LOCK:
            STATE = new
        open_now = market_open("IN") or market_open("US")
        WAKE.wait(60 * CFG["refresh_minutes"]["prices_market_open" if open_now else "prices_market_closed"])
        WAKE.clear()

class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != "/data.json":
            return super().do_GET()
        with LOCK:
            body = json.dumps(STATE).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="made-up sample data, no internet")
    ap.add_argument("--lan", action="store_true", help="allow other devices on your Wi-Fi (no password)")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    threading.Thread(target=worker, args=(Demo() if args.demo else Live(), args.demo), daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0" if args.lan else "127.0.0.1", args.port),
                                 partial(Handler, directory=str(ROOT / "static")))
    print(f"Open http://localhost:{args.port}  (Ctrl+C to stop)")
    server.serve_forever()
