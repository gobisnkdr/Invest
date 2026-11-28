import unittest, engine, app

class T(unittest.TestCase):
    def test_gold(self):
        self.assertAlmostEqual(engine.india_gold(311.034768, 100, 0, 0), 10000, places=4)
        self.assertAlmostEqual(engine.india_gold(311.034768, 100, 15, 3), 11845, places=4)
    def test_missing_data_pulls_to_50(self):
        s, c = engine.score({"a": 100, "b": None}, {"a": 50, "b": 50})
        self.assertEqual((s, c), (75, 50))
    def test_ranges_widen(self):
        r = engine.gold_ranges(100, [100 + (i % 3) for i in range(300)])
        self.assertEqual(len(r), 6)
        self.assertTrue(r[0]["low"] > r[5]["low"] and r[0]["high"] < r[5]["high"])
    def test_backtest_flat(self):
        m = {f"2026-{i:02d}": 100 for i in range(1, 11)}
        b = engine.backtest({"x": m}, m, top=1, cost=0)
        self.assertEqual((b["months"], b["strategy_pct"]), (3, 0))
    def test_demo_refresh(self):
        import tempfile, pathlib
        app.DATA = pathlib.Path(tempfile.mkdtemp())
        d = app.refresh(app.Demo(), app.Cache(), True)
        for m in ("IN", "US"):
            self.assertEqual(sum(s["top"] and s["market"] == m for s in d["stocks"]), 10)
        app.refresh(app.Demo(), app.Cache(), True)  # no duplicate log rows
        self.assertEqual(len((app.DATA / "picks_demo.csv").read_text().splitlines()), 21)
        self.assertFalse(d["errors"])

if __name__ == "__main__":
    unittest.main()
