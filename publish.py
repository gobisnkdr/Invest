#!/usr/bin/env python3
"""Fetch data once and write a static site to ./site (used by GitHub Actions)."""
import argparse, json, shutil, sys
import app

ap = argparse.ArgumentParser()
ap.add_argument("--demo", action="store_true")
args = ap.parse_args()
data = app.refresh(app.Demo() if args.demo else app.Live(), app.Cache(), args.demo)
for e in data["errors"]:
    print("warning:", e)
for market in ("IN", "US"):
    if sum(s["market"] == market for s in data["stocks"]) < app.CFG["top_n"]:
        sys.exit(f"Too little {market} data; keeping the previously published site.")
site = app.ROOT / "site"
shutil.copytree(app.ROOT / "static", site, dirs_exist_ok=True)
(site / "data.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
print("Site written to", site)
