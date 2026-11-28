# Invest Desk

## Run (Windows / Mac / Linux, Python 3.9+)
    pip install -r requirements.txt tzdata
    python app.py
Open http://localhost:8000. Try `python app.py --demo` for made-up sample data.
Keep the terminal running: refresh, alerts and the pick log work only while it runs.

## Phone
`python app.py --lan`, then open http://<computer-ip>:8000 on the same Wi-Fi.
Anyone on that Wi-Fi can open it, so use home Wi-Fi only. Installing as an app works on
localhost; over plain http on a phone you get a browser page or shortcut.
Do not expose it to the internet.

## How it works
- Tracks 30 stocks (config.json) and shows the top 10 per market.
- Score = valuation 20, growth 25, quality 20, momentum 20, news 10, macro 5.
  Missing factors pull the score toward 50. Debt/equity is ignored for lenders.
- News score is simple keyword counting. No AI model is used.
- Macro score per sector is a manual judgment in config.json: review it monthly.
- Gold India price is an estimate; check duty and GST in config.json.
- Data: Yahoo Finance through the unofficial yfinance library, and Google News RSS.
  Both are for personal use, can be delayed or break, and may have gaps. Verify before investing.

## Test
    python -m unittest test_engine -v
