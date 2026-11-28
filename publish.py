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
site.mkdir(exist_ok=True)
# web files may sit in ./static or directly in the repository root (phone uploads)
source = app.ROOT / "static" if (app.ROOT / "static").is_dir() else app.ROOT
WEB = ["index.html", "app.js", "sw.js", "manifest.json", "icon.svg", "icon-192.png", "icon-512.png"]
missing = [f for f in WEB if not (source / f).is_file()]
if missing:
    sys.exit("Missing files, please upload: " + ", ".join(missing))
for name in WEB:
    shutil.copy(source / name, site / name)
(site / "data.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
print("Site written to", site)
