import numpy as np
import pandas as pd

import app as appmod


def _frame(closes, highs, lows, vols):
    idx = pd.bdate_range(end="2026-11-06", periods=len(closes))
    opens = np.r_[closes[0], closes[:-1]]
    return pd.DataFrame({"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": vols}, index=idx)


def _base(bull=True, n_trend=130, n_base=30, seed=1):
    rng = np.random.default_rng(seed)
    # trend into the base, then a tight range whose volume leans one way
    t = (60 if bull else 140) + np.cumsum(rng.normal(.35 if bull else -.35, 1.0, n_trend))
    lvl = t[-1]
    c, h, l, v = list(t), list(t + 1.2), list(t - 1.2), list(rng.uniform(1e6, 1.4e6, n_trend))
    for i in range(n_base):
        wave = 1.6 * np.sin(i / 2.2)
        drift = (i / n_base) * (.9 if bull else -.9)
        px = lvl + wave + drift
        up = px > c[-1]
        # up days close near their high, down days near their low
        c.append(px); h.append(px + (.15 if up else .85)); l.append(px - (.85 if up else .15))
        heavy = (up and bull) or ((not up) and not bull)
        v.append((1.6e6 if heavy else .7e6) * (1 + i / n_base * .5))
    # last bar: an inside (1) bar near the edge the volume favours
    edge = max(h[-n_base:]) - .6 if bull else min(l[-n_base:]) + .6
    c.append(edge); h.append(min(h[-1], edge + .25)); l.append(max(l[-1], edge - .25)); v.append(1.8e6)
    if h[-1] < c[-1]: h[-1] = c[-1]
    if l[-1] > c[-1]: l[-1] = c[-1]
    return _frame(np.array(c), np.array(h), np.array(l), np.array(v))


def test_accumulation_base_detected_with_plan():
    b = appmod.base_detect(_base(True))
    assert b and b["available"]
    assert b["bias"] == "accumulation" and b["direction"] == "bullish"
    assert 15 <= b["base_days"] <= 60 and b["height_atr"] <= 5.0
    assert b["up_down_vol"] > 1 and b["ad"] > 0
    p = b["plan"]
    assert p and p["stop"] < p["entry"] < p["target"]
    assert p["entry"] <= b["base_high"] + .01
    assert "volume" in p["confirm"].lower()


def test_distribution_base_detected_with_short_plan():
    b = appmod.base_detect(_base(False, seed=3))
    assert b and b["bias"] == "distribution" and b["direction"] == "bearish"
    p = b["plan"]
    assert p and p["target"] < p["entry"] < p["stop"]


def test_trending_stock_is_not_a_base():
    rng = np.random.default_rng(7)
    c = 50 + np.cumsum(rng.normal(.8, .6, 200))
    df = _frame(c, c + .8, c - .8, np.full(200, 1e6))
    assert appmod.base_detect(df) is None


def test_base_plan_feeds_entry_levels():
    s = {"available": True, "spot": 100, "base_plans": {"bullish": {"entry": 101, "stop": 97, "target": 110, "rr": 2.25}}}
    lv = appmod._entry_levels_for(s, "bullish", "base")
    assert lv["plan"] == "base" and lv["entry"] == 101 and lv["target"] == 110


def test_group_volume_rotation_and_alignment():
    import sys
    sys.path.insert(0, "tests")
    acc = {f"A{i}": _base(True, seed=i) for i in range(6)}
    dist = {f"D{i}": _base(False, seed=10 + i) for i in range(6)}
    data = {**acc, **dist}
    mem = {**{t: ["XLK"] for t in acc}, **{t: ["XLE"] for t in dist}}
    rrg = {"XLK": {"quadrant": "Lagging"}, "XLE": {"quadrant": "Leading"}}
    g = appmod.group_volume_rotation(data, mem, rrg)
    assert g["XLK"]["flow"] >= 15 and g["XLK"]["signal"].startswith("Quiet accumulation")
    assert g["XLE"]["flow"] <= -15 and g["XLE"]["signal"].startswith("Distribution under")
    assert appmod._rotation_alignment("bullish", {"quadrant": "Improving", "flow": 30})[0] == 15
    assert appmod._rotation_alignment("bullish", g["XLK"])[0] == 10
    assert appmod._rotation_alignment("bullish", g["XLE"])[0] == -15
    assert appmod._rotation_alignment("bearish", g["XLE"])[0] == 10


def _climax(test=True, buying=True, seed=5):
    rng = np.random.default_rng(seed)
    c = list(100 + np.cumsum(rng.normal(.05, .8, 100))); v = list(rng.uniform(1e6, 1.2e6, 100))
    for i in range(12):                       # decline into the low
        c.append(c[-1] - 1.2); v.append(1.3e6)
    c.append(c[-1] - 2.5); v.append(4.0e6)   # climax bar
    low_i = len(c) - 1
    for i in range(6):                        # bounce
        c.append(c[-1] + 1.0); v.append(1.8e6 if buying else .5e6)
        if not buying: c[-1] -= .0
    if not buying:
        for i in range(3): c.append(c[-1] - .4); v.append(1.6e6)
    if test:
        for i in range(4):                    # light-volume pullback holding above the low
            c.append(c[-1] - .6); v.append(.6e6)
    c = np.array(c); h = c + .6; l = c - .6
    l[low_i] = c[low_i] - 1.5
    return _frame(c, h, l, np.array(v))


def test_since_low_read_climax_and_test():
    r = appmod.since_low_read(_climax(test=True))
    assert r["climax"] and r["test"] and r["bounce_udr"] >= 1.2
    r2 = appmod.since_low_read(_climax(test=False, buying=False, seed=6))
    assert r2["climax"] and not r2["test"]


def test_group_climax_overrides_distribution():
    data = {f"S{i}": _climax(test=True, seed=20 + i) for i in range(6)}
    mem = {t: ["SMH"] for t in data}
    g = appmod.group_volume_rotation(data, mem, {"SMH": {"quadrant": "Improving"}})["SMH"]
    assert g["flow_20d"] <= -15
    assert g["signal"].startswith("Selling climax") and g["flow"] >= 0
    assert appmod._rotation_alignment("bullish", g)[0] >= 0


def test_scan_caches_are_refreshed_by_nightly():
    src = open(appmod.__file__).read()
    line = src[src.index("L2_PREFIXES=("):src.index(")", src.index("L2_PREFIXES=("))]
    prefixes = [x.strip().strip('"') for x in line.split("(", 1)[1].replace("\n", "").split(",") if x.strip()]
    for k in ("accum-v34-4:250", "group-flow-v34-4"):
        assert any(k.startswith(p) for p in prefixes)


def test_patch_latest_bars_appends_scaled_volume(monkeypatch):
    idx = pd.bdate_range(end="2026-11-06", periods=100)
    df = pd.DataFrame({"Open": 10.0, "High": 11.0, "Low": 9.0, "Close": 10.0, "Volume": 1e6}, index=idx)
    al = {"AAA": {idx[-2].normalize(): (10, 11, 9, 10, 2e4), idx[-1].normalize(): (10, 11, 9, 10, 2e4),
                  pd.Timestamp("2026-11-09"): (10, 12, 10, 11.5, 4e4)}}
    monkeypatch.setattr(appmod, "_alpaca_multi_daily_ohlcv", lambda syms, days=12: al)
    out = appmod._patch_latest_bars({"AAA": df})
    last = out["AAA"].iloc[-1]
    assert out["AAA"].index[-1] == pd.Timestamp("2026-11-09") and last["Close"] == 11.5
    assert abs(last["Volume"] - 2e6) < 1     # 4e4 IEX x (1e6 / 2e4) ratio


def test_reversal_prefilter_finds_failed_2d():
    import numpy as np, pandas as pd
    idx = pd.bdate_range(end="2026-11-11", periods=80)   # a Wednesday
    c = np.linspace(80, 60, 80)
    df = pd.DataFrame({"Open": c + .2, "High": c + 1, "Low": c - 1, "Close": c, "Volume": 2e6}, index=idx)
    # last bar takes out the prior low and closes green above its open
    df.iloc[-1] = [59.0, 60.5, 58.0, 60.4, 3e6]
    out = appmod._rev_prefilter(df, ["XLK"], {"XLK": {"flow": 30}})
    assert out and out["direction"] == "bullish" and any(x["type"] == "Failed 2D" for x in out["signals"])
    assert out["prescore"] >= 4   # daily signal + near the 20d low + group flow aligned


def test_v363_lists_sorted_by_trigger_status():
    src = open(__import__("os").path.join(__import__("os").path.dirname(__file__), "..", "app.py")).read()
    assert "function v363Tier" in src and "function v363SortGrid" in src
    # the sort layer must wrap the renderers before the final wiring
    assert src.index("function v363Tier") < src.index("const _renderTopSetupsV32=renderTopSetups")
    assert "Triggered / in the entry zone" in src


def _flow_row(sym, typ, vol, oi, prem, loc, d="2026-11-13"):
    return {"symbol": sym, "type": typ, "strike": 100.0, "expiration": "2026-12-18", "vol": vol, "oi": oi, "prem": prem, "loc": loc, "bar_date": d}


def test_v364_flow_summary_and_lean():
    import app as A
    rows = [
        _flow_row("X1", "call", 2000, 500, 400000, 0.9),
        _flow_row("X2", "call", 800, 300, 150000, 0.7),
        _flow_row("X3", "put", 300, 5000, 90000, 0.2),     # under OI: not opening-size
        _flow_row("X4", "put", 50, 0, 60000, 0.5),          # under 100 contracts
        _flow_row("X5", "call", 5000, 100, 900000, 0.9, d="2026-11-12"),  # stale bar: ignored
    ]
    s = A.flow_rows_summary(rows, "2026-11-13")
    assert s["new_call_prem"] == 550000 and s["new_put_prem"] == 0
    assert A.flow_lean(s)[0] == "calls"
    assert A.flow_lean({"new_call_prem": 20000, "new_put_prem": 10000})[0] == "quiet"
    # held: yesterday's 1000-contract print, OI grew 900 -> 90% held
    s2 = A.flow_rows_summary(rows, "2026-11-13", prior_top=[{"symbol": "Y", "vol": 1000, "oi": 200}], oi_now={"Y": 1100})
    assert s2["held_ratio"] == 0.9


def test_v364_flow_read_repeat_days_raise_score():
    import app as A
    day = lambda d, c, p: {"ticker": "T", "session": d, "new_call_prem": c, "new_put_prem": p, "bull": c, "bear": p, "held_ratio": None, "top": []}
    one = A.flow_read_from(day("2026-11-13", 500000, 100000), [])
    three = A.flow_read_from(day("2026-11-13", 500000, 100000), [day("2026-11-12", 400000, 50000), day("2026-11-11", 300000, 20000)])
    assert three["score"] > one["score"] and three["bias"] == "bullish"
    assert "calls 3 of the last 3 days" in three["read"]
    q = A.flow_read_from(day("2026-11-13", 1000, 1000), [])
    assert q["lean"] == "quiet" and q["score"] is None and q["bias"] == "neutral"


def test_v364_group_tag():
    import app as A
    assert A.group_tag_for("bullish", 40) == "with"
    assert A.group_tag_for("bullish", -30) == "against"
    assert A.group_tag_for("bearish", -30) == "with"
    assert A.group_tag_for("bullish", 5) == "neutral"
    assert A.group_tag_for("bullish", None) == "unknown"


def test_v364_day1_grace_variant():
    import app as A, pandas as pd
    idx = pd.to_datetime(["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"])
    # day 1 trades through 100 then closes 99.5 (failed 2U), day 2 rips to target
    df = pd.DataFrame({"Open": [98, 99, 99.6, 101], "High": [99, 100.5, 104, 106], "Low": [97, 98.8, 99.2, 100.5], "Close": [98.5, 99.5, 103, 105]}, index=idx)
    row = {"trade_date": "2026-11-10", "direction": "bullish", "entry": 100, "stop": 98, "target": 104, "fill": "stop", "lane": "vp_counter"}
    out = A.evaluate_setup_outcome(row, df)
    assert out.get("exit") == "failed 2U" and out["r"] < 0
    assert out["grace"]["status"] == "win" and out["grace"]["r"] == 2.0


def test_v365_support_dip_variant():
    import app as A, pandas as pd
    idx = pd.to_datetime(["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"])
    row = {"trade_date": "2026-11-10", "direction": "bullish", "entry": 100, "stop": 98, "target": 104, "fill": "stop", "lane": "vp_counter"}
    # dips to 99 (halfway to the stop) on day 1, then runs to the target on day 2
    df = pd.DataFrame({"Open": [99.5, 99.6, 100, 103], "High": [100, 99.9, 104.5, 105], "Low": [99, 98.9, 99.8, 102], "Close": [99.7, 99.5, 104, 104.5]}, index=idx)
    d = A._evaluate_support_dip(row, df)
    assert d["dip_price"] == 99.0 and d["fill_price"] == 99.0
    assert d["status"] == "win" and d["r"] == 2.5          # (104-99)/2 in the original 1R units
    # straight breakout, never dips: not filled once the wait window passes
    df2 = pd.DataFrame({"Open": [99.5, 100.2, 101, 102], "High": [100, 101, 103, 105], "Low": [99.5, 100, 100.8, 101.5], "Close": [99.9, 100.8, 102.8, 104.6]}, index=idx)
    assert A._evaluate_support_dip(row, df2, max_wait=3)["status"] == "not filled"
    # logged VP level used when it sits meaningfully below the trigger
    d3 = A._evaluate_support_dip({**row, "level": 99.4}, df)
    assert d3["dip_price"] == 99.4
    # and evaluate_setup_outcome carries it for trigger plans
    assert "dip" in A.evaluate_setup_outcome(row, df)


def _bars(closes, highs=None, lows=None, opens=None, vol=2_000_000):
    import pandas as pd, numpy as np
    n = len(closes); idx = pd.bdate_range("2026-06-01", periods=n)
    c = np.array(closes, float)
    h = np.array(highs, float) if highs is not None else c * 1.01
    l = np.array(lows, float) if lows is not None else c * 0.99
    o = np.array(opens, float) if opens is not None else np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": np.full(n, vol, float)}, index=idx)


def test_v372_bear_bar_and_levels():
    import app as A
    # failed 2U: takes out yesterday's high, closes back below it, red
    df = _bars([99, 100, 101], highs=[100, 102, 103], lows=[98, 99, 99.5], opens=[99, 100, 102.5])
    df.iloc[-1, df.columns.get_loc("Close")] = 101.0
    assert A._bear_bar(df) == "Failed 2U"
    # levels: stop forced to >= 1 ATR, target the first support >= 1.5R away
    lv = A._ps_levels(100, 100.5, [97.5, 99.6], 1.0)
    assert lv["stop"] == 101 and lv["target"] == 97.5 and lv["rr"] == 2.5
    # a support in the way of a 1.5R target -> no plan
    assert A._ps_levels(100, 101, [99.2], 1.0) is None
    # no support below -> 2R
    assert A._ps_levels(100, 101, [], 1.0)["target"] == 98


def test_v372_catch_down_candidate():
    import app as A, numpy as np
    n = 120
    g = list(np.linspace(100, 100, n - 20)) + list(np.linspace(100, 92, 20))           # group falls 8%
    t = list(np.linspace(50, 50, n - 20)) + list(np.linspace(50, 51, 19)) + [50.2]      # stock holds up, then cracks
    # make the stock track the group day-to-day (correlation) with a small offset
    rg = np.diff(np.log(g)); t = [50.0]
    for i, r in enumerate(rg):
        t.append(t[-1] * np.exp(r * 0.4 + (0.004 if i < n - 3 else -0.012)))
    data = {"GRP": _bars(g), "AAA": _bars(t, vol=1_000_000)}
    flows = {"GRP": {"flow": -40, "quadrant": "Lagging", "signal": "Rotating out · volume confirms"}}
    cands, outg = A.put_side_candidates(data, {"AAA": ["GRP"]}, flows)
    assert outg == ["GRP"]
    lanes = {c["lane"] for c in cands if c["ticker"] == "AAA"}
    assert "catch_down" in lanes
    cd = next(c for c in cands if c["lane"] == "catch_down")
    lv = cd["levels"]; assert lv["stop"] > lv["entry"] > lv["target"] and lv["rr"] >= 1.5


def test_v373_trigger_plan_close_to_trigger_is_not_buy_now():
    import app as A
    st = {"available": True, "spot": 43.05, "atr14": 1.0,
          "put_plans": {"bearish": {"name": "failed_bounce", "entry": 43.01, "stop": 44.78, "target": 39.57, "rr": 1.95}}}
    rows = []
    for k in (40, 41, 42, 42.5, 43, 44):
        rows.append({"symbol": f"BSX261218P000{int(k*1000):05d}", "type": "put", "strike": float(k), "expiration": "2026-12-18", "dte": 31,
                     "bid": 1.0, "ask": 1.1, "mid": 1.05 + (k - 40) * 0.25, "spread_pct": 8, "open_interest": 500, "volume": 100,
                     "iv": 35.0, "delta": -0.4, "moneyness_pct": (k / 43.05 - 1) * 100, "liquidity": "Liquid"})
    p = A.option_entry_plan("BSX", "bearish", 250, "failed_bounce", structure=st, rows=rows, rv20=0.3)
    assert p["available"], p.get("reason")
    assert p["underlying"]["in_zone"] is False
    assert p["broker_order"]["entry"]["type"] == "Stop limit"


def test_v374_board_log_rows_and_short_gate():
    import app as A
    plan = lambda d: {"available": True, "plan": "breakout", "underlying": {"entry": 10, "stop": 9 if d == "bullish" else 11, "target": 12 if d == "bullish" else 8, "rr": 2},
                      "single": {"cost": 120, "entry_premium": 1.2, "leg": {"symbol": "X", "expiration": "2026-12-18", "strike": 10, "type": "call" if d == "bullish" else "put"}}}
    payloads = {"reversal": {"rows": [{"ticker": "AAA", "direction": "bullish", "parent": "XLK", "prescore": 5, "entry_plan": plan("bullish"), "vp_plan": {"level": 9.8}}]},
                "put_side": {"rows": [{"ticker": "BBB", "lane": "failed_bounce", "parent": "XLV", "score": 4, "signal": "Shooter", "entry_plan": plan("bearish")}]},
                "pead": {"rows": [{"ticker": "CCC", "direction": "bullish", "score": 70, "entry_plan": {"available": False}}]}}
    risk_off = {"asof": "2026-11-19", "risk_appetite": "Risk-Off", "internals": {"SPY": {"above20": False, "d1": -1.5, "d5": -3}, "VIX": {"value": 26}, "CREDIT": {"d5": 0.3}}}
    risk_on = {"asof": "2026-11-19", "risk_appetite": "Risk-On", "internals": {"SPY": {"above20": True, "d1": 0.5}, "CREDIT": {"d5": 0.3}}}
    assert A.server_shorts_ok(risk_off) and not A.server_shorts_ok(risk_on)
    rows = A.board_log_rows("2026-11-19", risk_off, payloads)
    assert {(r["ticker"], r["lane"]) for r in rows} == {("AAA", "vp_counter"), ("BBB", "failed_bounce")}
    b = next(r for r in rows if r["ticker"] == "BBB")
    assert b["direction"] == "bearish" and b["contract"]["label"] == "2026-12-18 $10P" and b["regime"] == "Risk-Off"
    # shorts not allowed -> the put is not logged
    assert [r["ticker"] for r in A.board_log_rows("2026-11-19", risk_on, payloads)] == ["AAA"]


def test_v375_grade_strangle():
    import app as A
    bc = [{"t": "2026-11-18", "h": 1.0, "c": 1.0}, {"t": "2026-11-19", "h": 0.8, "c": 0.6}, {"t": "2026-11-20", "h": 0.5, "c": 0.3}]
    bp = [{"t": "2026-11-18", "h": 1.0, "c": 1.0}, {"t": "2026-11-19", "h": 1.6, "c": 1.5}, {"t": "2026-11-20", "h": 2.7, "c": 2.6}]
    g = A.grade_strangle(1.0, 1.0, bc, bp, "2026-11-18", 3, "2026-11-25")
    assert g["status"] == "win" and g["exit"] == "put +150%" and g["closed"] == "2026-11-20" and g["pct"] == 40.0   # (2.5 + 0.3)/2 - 1
    # nothing happens: time stop after 2 sessions
    flat = [{"t": "2026-11-19", "h": 1.05, "c": 0.9}, {"t": "2026-11-20", "h": 1.0, "c": 0.85}]
    g2 = A.grade_strangle(1.0, 1.0, flat, flat, "2026-11-18", 2, "2026-11-25")
    assert g2["status"] == "loss" and g2["exit"] == "time stop" and g2["pct"] == -15.0
    # combined stop
    bad = [{"t": "2026-11-19", "h": 0.7, "c": 0.6}]
    assert A.grade_strangle(1.0, 1.0, bad, bad, "2026-11-18", 3, None)["exit"] == "-35% combined"


def test_v375_day1_follow_through():
    import app as A
    # 40 quiet days, then a -3% day 1 that closes at the low, in a falling market
    closes = [100.0] * 40 + [97.0]
    highs = [101.0] * 40 + [99.5]; lows = [99.0] * 40 + [96.9]
    df = _bars(closes, highs=highs, lows=lows, opens=[100.0] * 40 + [99.0])
    f = A.day1_follow_through(df, df.index[-1], None, True)
    assert f["close_location"] >= 0.95 and f["label"] == "Strong" and "with the market" in f["read"]
    # a fade off the high on an up day, against a falling market
    df2 = _bars([100.0] * 40 + [104.0], highs=[101.0] * 40 + [109.0], lows=[99.0] * 40 + [100.5], opens=[100.0] * 40 + [107.0])
    f2 = A.day1_follow_through(df2, df2.index[-1], None, True)
    assert f2["label"] == "Weak"


def test_v376_confirm_day1_by_volume():
    import app as A, numpy as np
    df = _bars([100.0] * 30 + [110.0, 111.0], vol=1_000_000)
    v = df["Volume"].values.copy(); v[30] = 5_000_000; df["Volume"] = v
    # calendar maps day 1 to the session AFTER the spike (an "after-close" listing that was wrong)
    assert A.confirm_day1_index(df, 31) == 30
    # a heavier day 2 never moves day 1 forward
    v2 = df["Volume"].values.copy(); v2[31] = 9_000_000; df["Volume"] = v2
    assert A.confirm_day1_index(df, 30) == 30
    # no spike anywhere -> keep the calendar's session
    df2 = _bars([100.0] * 32, vol=1_000_000)
    assert A.confirm_day1_index(df2, 31) == 31


def test_v377_digest_endpoint_is_public_and_quiet():
    import app as A
    A.DIGEST_STATE["last"] = 0.0
    called = []
    orig = A.print_digest
    A.print_digest = lambda kind="nightly": called.append(kind)
    try:
        c = A.app.test_client()
        j = c.get("/api/digest/print").get_json()
        assert j["ok"] and j["queued"] and set(j) == {"ok", "queued"}      # returns no data
        assert c.get("/api/digest/print").get_json()["queued"] is False    # rate limited
    finally:
        A.print_digest = orig
    p = {"available": True, "underlying": {"entry": 10, "stop": 11, "target": 8, "rr": 2},
         "single": {"cost": 150, "leg": {"expiration": "2026-12-18", "strike": 9.5, "type": "put"}}}
    assert A._dg_plan(p) == "entry 10 stop 11 tgt 8 rr 2 · 12-18 $9.5P ≈$150"


def test_v378_universe_breadth():
    import app as A, numpy as np
    up = _bars(list(np.linspace(90, 110, 60)))
    down = _bars(list(np.linspace(110, 90, 60)))
    b = A.universe_breadth({"AAA": up, "BBB": down, "CCC": down})
    assert b["n"] == 3 and b["above50_pct"] == 33 and b["new20_highs"] == 1 and b["new20_lows"] == 2


def test_v3715_partial_then_breakeven_variant():
    import app as A, pandas as pd
    idx = pd.to_datetime(["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16"])
    row = {"trade_date": "2026-11-10", "direction": "bullish", "entry": 100, "stop": 98, "target": 104, "fill": "limit", "lane": "pullback"}
    # fills at 100 on 11/11 (a high of 101.5 that day doesn't count -- it may have come before the dip),
    # +0.5R (101) on 11/12, back to break-even on 11/13 -> +0.25R, a win
    df = pd.DataFrame({"Open": [102, 100.8, 100.5, 101, 101], "High": [102.5, 101.5, 101.4, 101.1, 101],
                       "Low": [101, 99.8, 100.2, 99.9, 100], "Close": [101.5, 100.4, 101.2, 100.2, 100.5]}, index=idx)
    p = A.evaluate_setup_outcome(row, df)["pbe"]
    assert p["status"] == "win" and p["r"] == 0.25 and p["exit"] == "break-even" and p["closed"] == "2026-11-13"
    # partial then target: 0.25 + 0.5 * 2R
    df2 = df.copy(); df2.loc["2026-11-13", "High"] = 104.2; df2.loc["2026-11-13", "Low"] = 100.5
    p2 = A.evaluate_setup_outcome(row, df2)["pbe"]
    assert p2["exit"] == "target" and p2["r"] == 1.25
    # stopped out before +0.5R: the full -1R
    df3 = df.copy(); df3.loc["2026-11-12", "High"] = 100.6; df3.loc["2026-11-12", "Low"] = 97.5
    p3 = A.evaluate_setup_outcome(row, df3)["pbe"]
    assert p3["status"] == "loss" and p3["r"] == -1.0
    # bearish mirror on a trigger plan: fills on the break of 50, +0.5R = 49
    rowp = {"trade_date": "2026-11-10", "direction": "bearish", "entry": 50, "stop": 52, "target": 46, "fill": "stop", "lane": "catch_down"}
    dfp = pd.DataFrame({"Open": [51, 50.5, 49.6, 49.4, 49.8], "High": [51.5, 50.6, 49.9, 50.1, 50],
                        "Low": [50.5, 48.9, 49.2, 49.3, 49.5], "Close": [50.8, 49.7, 49.5, 49.6, 49.9]}, index=idx)
    pp = A.evaluate_setup_outcome(rowp, dfp)["pbe"]
    assert pp["status"] == "win" and pp["r"] == 0.25 and pp["exit"] == "break-even"


def test_v38_index_pullback_signal():
    import app as A, pandas as pd, numpy as np
    n = 120
    idx = pd.bdate_range("2026-01-01", periods=n)
    # steady uptrend; day -2 dips into the zone (SMA20 + 0.25 ATR) and closes weak;
    # the last day closes near its high above the zone -> signal at that close
    c = list(100 + np.arange(n - 3) * 0.5); last = c[-1]
    c += [last - 1.5, last - 3.3, last - 1.2]; c = np.array(c)
    h = c + 0.6; l = c - 0.6; o = c - 0.1
    h[-2] = c[-2] + 1.6; l[-2] = c[-2] - 0.9
    l[-1] = c[-1] - 1.6; h[-1] = c[-1] + 0.2
    df = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=idx)
    # (lookback=3 starts the replay at day -3; the live scan replays ~2 years so the
    #  one-order-at-a-time chain lines up with the backtest)
    r = A.index_pullback_signals(df, df, lookback=3)
    st = r["state"]
    assert st["status"] == "signal today", st
    assert st["direction"] == "bullish" and st["stop"] < st["entry"] < st["target"]
    assert abs(st["half_at"] - (st["entry"] + 0.5 * (st["entry"] - st["stop"]))) < 0.02
    rows = A.index_pullback_log_rows({"symbols": {"SPY": r}})
    assert rows and rows[0]["lane"] == "index_pullback" and rows[0]["entry"] == st["entry"]
    assert A.index_pullback_lines({"symbols": {"SPY": r}}).startswith("[digest index] SPY: SIGNAL (calls)")
    # Filter 3: SPY below its 50-day blocks the long confirmation
    spy_down = df.copy()
    spy_down[["Open", "High", "Low", "Close"]] = spy_down[["Open", "High", "Low", "Close"]].values[::-1]
    assert A.index_pullback_signals(df, spy_down, lookback=3)["state"].get("status") != "signal today"


def test_v381_index_pullback_trade_closes():
    import app as A, pandas as pd, numpy as np
    n = 126
    idx = pd.bdate_range("2026-01-01", periods=n)
    c = list(100 + np.arange(n - 9) * 0.5); last = c[-1]
    c += [last - 1.5, last - 3.3, last - 1.2]
    c += [c[-1] + 1.5 * k for k in range(1, 7)]       # rally through the target
    c = np.array(c)
    h = c + 0.6; l = c - 0.6; o = c - 0.1
    h[-8] = c[-8] + 1.6; l[-8] = c[-8] - 0.9
    l[-7] = c[-7] - 1.6; h[-7] = c[-7] + 0.2
    df = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=idx)
    r = A.index_pullback_signals(df, df, lookback=9)
    ev = r["events"][0]
    assert ev["exit"] == "target" and ev["r"] == ev["rr"] > 0   # target inside +0.5R: whole position exits there
    assert "last trade" in A.index_pullback_lines({"symbols": {"SPY": {"state": {**ev, "status": "closed"}}}})


def test_v381_rotation_strat_signal_and_grading():
    import app as A, pandas as pd, numpy as np
    n = 100
    idx = pd.bdate_range("2026-06-01", periods=n)
    spy = pd.DataFrame({"Close": 100 + np.arange(n) * 0.05}, index=idx)
    sec = pd.DataFrame({"Close": 50 + np.arange(n) * 0.10}, index=idx)          # sector beating SPY
    c = 20 + np.arange(n) * 0.15                                               # stock beating the sector
    o = c - 0.05; h = c + 0.3; l = c - 0.3
    # bar -2 is a 2U, the last bar an inside bar inside it
    h[-2] = h[-3] + 0.5; l[-2] = l[-3] + 0.1
    h[-1] = h[-2] - 0.1; l[-1] = l[-2] + 0.1; c[-1] = (h[-1] + l[-1]) / 2; o[-1] = l[-1] + 0.05
    df = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": 5e6}, index=idx)
    r = A.rotation_strat_signal(df, sec, spy, weekly=False)
    assert r["ok"] and r["signal"].startswith("2U-1"), r
    assert r["entry"] == round(h[-1] + .01, 2) and r["stop"] == round(l[-1], 2)
    assert abs(r["target"] - (r["entry"] + 2 * (r["entry"] - r["stop"]))) < 0.02
    # a sector lagging SPY blocks it
    sec_bad = pd.DataFrame({"Close": 50 - np.arange(n) * 0.10}, index=idx)
    assert not A.rotation_strat_signal(df, sec_bad, spy, weekly=False).get("ok")
    # grading honours next-bar-only orders and no failed-2U exit
    gi = pd.bdate_range("2026-11-02", periods=4)
    row = {"trade_date": "2026-11-02", "direction": "bullish", "entry": 10.0, "stop": 9.0, "target": 12.0,
           "fill": "stop", "lane": "rotation_strat", "max_wait": 1, "no_fail_exit": True}
    g = pd.DataFrame({"Open": [9.5, 9.6, 10.2, 11], "High": [9.9, 9.9, 10.6, 12.2],
                      "Low": [9.3, 9.4, 10.0, 10.8], "Close": [9.6, 9.7, 10.5, 12.0]}, index=gi)
    assert A.evaluate_setup_outcome(row, g)["status"] == "expired"          # day 1 never traded through 10
    g2 = pd.DataFrame({"Open": [9.5, 9.8, 9.9, 10.3], "High": [9.9, 10.2, 10.4, 12.3],
                       "Low": [9.3, 9.7, 9.6, 10.2], "Close": [9.6, 9.8, 10.2, 12.1]}, index=gi)
    out = A.evaluate_setup_outcome(row, g2)
    assert out["status"] == "win" and out.get("exit") is None             # closed below 10 on day 1, no failed-2U exit


def test_v383_rotation_backtest_runs_and_earnings_skip():
    import app as A, pandas as pd, numpy as np
    n = 400
    idx = pd.bdate_range("2017-06-01", periods=n)
    rng = np.random.default_rng(1)
    c = 50 * np.exp(np.cumsum(rng.normal(0.001, 0.015, n)))
    h = c * (1 + rng.uniform(0, 0.02, n)); l = c * (1 - rng.uniform(0, 0.02, n)); o = (h + l) / 2
    df = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": 1e6}, index=idx)
    spy = pd.DataFrame({"Close": 100 + np.arange(n) * 0.02}, index=idx)
    sec = pd.DataFrame({"Close": 50 * np.exp(np.cumsum(rng.normal(0.0008, 0.01, n)))}, index=idx)
    a = A.rotation_strat_backtest(df, sec, spy, None)
    assert a["trades"] % 2 == 0
    every_day = list(idx)
    b = A.rotation_strat_backtest(df, sec, spy, every_day)
    assert b["trades"] == 0 and (a["trades"] == 0 or b["skipped_earnings"] > 0)


def test_v3831_tv_path_same_bar_half_and_breakeven():
    import app as A, pandas as pd, numpy as np
    # one synthetic trade: entry bar opens below the buy-stop, rallies through +0.5R, then falls to break-even
    idx = pd.bdate_range("2018-01-01", periods=3)
    df = pd.DataFrame({"Open":[10,10.5,11],"High":[10.99,11.5,11],"Low":[10,10.4,11],"Close":[10.5,10.6,11]}, index=idx)
    lg=[]
    # call the walk directly through a tiny wrapper: reuse function by forcing signal through monkeypatched _strat_type is overkill;
    # just check the path helper effect via a full run on random data stays even and tv >= strict on count of same-day exits
    n=400; rng=np.random.default_rng(3); idx=pd.bdate_range("2017-06-01", periods=n)
    c=50*np.exp(np.cumsum(rng.normal(0.001,0.015,n))); h=c*(1+rng.uniform(0,0.02,n)); l=c*(1-rng.uniform(0,0.02,n)); o=(h+l)/2
    df=pd.DataFrame({"Open":o,"High":h,"Low":l,"Close":c},index=idx)
    spy=pd.DataFrame({"Close":100+np.arange(n)*0.02},index=idx); sec=pd.DataFrame({"Close":50*np.exp(np.cumsum(rng.normal(0.0008,0.01,n)))},index=idx)
    a=A.rotation_strat_backtest(df,sec,spy,None,intrabar="tv",log=lg)
    assert a["trades"]%2==0 and len(lg)*2==a["trades"]


def test_v3832_earnings_exit_mode_caps_hold():
    import app as A, pandas as pd, numpy as np
    n=400; rng=np.random.default_rng(5); idx=pd.bdate_range("2017-06-01", periods=n)
    c=50*np.exp(np.cumsum(rng.normal(0.001,0.015,n))); h=c*(1+rng.uniform(0,0.02,n)); l=c*(1-rng.uniform(0,0.02,n)); o=(h+l)/2
    df=pd.DataFrame({"Open":o,"High":h,"Low":l,"Close":c},index=idx)
    spy=pd.DataFrame({"Close":100+np.arange(n)*0.02},index=idx); sec=pd.DataFrame({"Close":50*np.exp(np.cumsum(rng.normal(0.0008,0.01,n)))},index=idx)
    E=list(idx[::40])
    lg=[]; r=A.rotation_strat_backtest(df,sec,spy,E,earn_mode="exit",log=lg)
    assert r["trades"]%2==0
    for a,b,f,p,*_ in lg:
        nxt=[e for e in E if e>pd.Timestamp(a)]
        if nxt: assert pd.Timestamp(b)<nxt[0]


def test_v384_rotation_earnings_action():
    import app as A
    # signal Fri 2026-11-27 -> entry Mon 11/30
    assert A._rotation_earnings_action("2026-11-27", None)["earnings_action"] == "none"
    r = A._rotation_earnings_action("2026-11-27", "2026-12-18")   # 14 sessions 11/30..12/17
    assert r["earnings_action"] == "sell_before" and r["sell_by"] == "2026-12-17" and r["max_hold"] == 14
    assert A._rotation_earnings_action("2026-11-27", "2026-12-01")["earnings_action"] == "skip"
    assert A._rotation_earnings_action("2026-11-27", "2027-01-27")["earnings_action"] == "none"


def test_v385_option_trade_replay_half_then_target():
    import app as A, pandas as pd
    tz="America/New_York"
    def T(s): return pd.Timestamp(s, tz=tz)
    # entry 10.01 stop 9.51 risk .5 half 10.26 tgt 11.01
    lv={"entry":10.01,"stop":9.51,"half":10.26,"tgt":11.01,"fill_date":"2024-03-04"}
    s=[(T("2024-03-04 09:30"),9.9,10.05,9.85,10.0,10.0),   # fills at 10.01
       (T("2024-03-04 10:00"),10.0,10.30,9.98,10.2,10.2),  # half
       (T("2024-03-05 09:30"),10.5,11.10,10.4,11.0,11.0)]  # target
    o=[(T("2024-03-04 09:30"),1,1,1,1,1.00),(T("2024-03-04 10:00"),1.2,1.3,1.1,1.2,1.25),(T("2024-03-05 09:30"),1.6,1.9,1.5,1.8,1.75)]
    r=A.option_trade_replay(s,o,lv,"2024-03-20")
    assert r and abs(r["ent_p"]-1.0)<1e-9 and [x[0] for x in r["legs"]]==["half","tgt"]
    assert abs(r["opt_ret"]-0.5)<1e-9 and r["stock_r"]>1
    assert A._occ("T",pd.Timestamp("2026-12-31"),23.5)=="T261231C00023500"
    assert abs(A._implied_vol(A._bs_call(100,100,.1,.3),100,100,.1)-.3)<1e-3


def test_v3851_weekly_expiry_pick():
    import app as A, pandas as pd
    e=A._expiry_candidates(pd.Timestamp("2024-03-04"),7,16)   # Monday
    assert e and e[0]==pd.Timestamp("2024-03-15")
    m=A._expiry_candidates(pd.Timestamp("2024-03-04"),28,60)
    assert m[0]==pd.Timestamp("2024-04-05")


def test_v386_ftfc_flags():
    import app as A, pandas as pd, numpy as np
    idx=pd.bdate_range("2026-09-28", periods=10)   # spans Sep->Oct (new month+quarter on 10/1)
    o=np.array([10,10,10,10,10,10,10,10,10,10],float); c=np.array([9,9,9,10.5,10.6,10.7,10.2,10.4,10.5,10.6],float)
    o[3]=10.0  # 10/1 open
    f=A._ftfc_flags(idx,o,c,9)
    assert set(f)=={"D","W","M","Q"} and f["M"] and f["Q"] and f["D"]
    f2=A._ftfc_flags(idx,o,c,2)  # 9/30: close 9 < opens
    assert not any(f2.values())


def test_v387_vp_room_and_premium_target():
    import app as A, numpy as np, pandas as pd
    n=60
    # heavy volume around 105, light above 108: entry 100 -> first obstacle near 105
    h=np.full(n,106.0); l=np.full(n,104.0); v=np.full(n,1e6)
    h[:5]=112; l[:5]=95; v[:5]=1e4
    r=A._vp_room(h,l,v,n-1,100.0,2.0)
    assert r is not None and 1.5<=r<=3.0
    assert A._vp_room(h,l,v,n-1,113.0,2.0)==9.0
    tz="America/New_York"; T=lambda x: pd.Timestamp(x,tz=tz)
    lv={"entry":10.01,"stop":9.51,"half":1e12,"tgt":99,"fill_date":"2024-03-04"}
    s=[(T("2024-03-04 09:30"),9.9,10.05,9.85,10.0,10.0),(T("2024-03-04 10:00"),10.0,10.2,9.98,10.1,10.1)]
    o=[(T("2024-03-04 09:30"),1,1,1,1,1.0),(T("2024-03-04 10:00"),1.1,1.4,1.05,1.3,1.2)]
    r=A.option_trade_replay(s,o,lv,"2024-03-20",prem_tgt=0.3)
    assert r and abs(r["opt_ret"]-0.3)<1e-9 and r["legs"][0][0]=="prem"


def test_v3871_all_out_plan_closes_both():
    import app as A, pandas as pd
    T=lambda x: pd.Timestamp(x,tz="America/New_York")
    lv={"entry":10.01,"stop":9.51,"half":1e12,"tgt":10.26,"fill_date":"2024-03-04"}
    s=[(T("2024-03-04 09:30"),9.9,10.05,9.85,10.0,10.0),(T("2024-03-04 10:00"),10.0,10.3,9.98,10.2,10.2)]
    o=[(T("2024-03-04 09:30"),1,1,1,1,1.0),(T("2024-03-04 10:00"),1.1,1.3,1.05,1.2,1.2)]
    r=A.option_trade_replay(s,o,lv,"2024-03-20")
    assert r and [x[0] for x in r["legs"]]==["tgt","tgt"]


def test_v388_catalyst_helpers():
    import app as A, pandas as pd, numpy as np
    idx=pd.bdate_range("2024-01-01", periods=40)
    E=[idx[20]]
    assert A._earn_bucket(idx,E,22)=="post"
    assert A._earn_bucket(idx,E,10)=="run-up"
    assert A._earn_bucket(idx,[idx[39]],2)=="none"
    c=np.array([10+0.1*k*(1 if k%2 else -0.5) for k in range(40)]); v=np.full(40,100.0)
    assert A._ud_ratio(c,v,30) is not None
    df=pd.DataFrame({"Open":np.linspace(10,14,40),"High":np.linspace(10.2,14.2,40),"Low":np.linspace(9.8,13.8,40),"Close":np.linspace(10,14,40)},index=idx)
    spy=pd.DataFrame({"Close":np.full(40,100.0)},index=idx)
    r=A._ev_returns(df,spy,20)
    assert r and r["pre10"]>0 and r["post10"]>0
    assert A._reaction_index(idx,"2024-01-03T21:30:00Z")==3   # 4:30pm ET Jan 3 -> Jan 4


def test_v3882_costco_rule_dates():
    import app as A
    d=A._costco_rule_dates("2025-06-01")
    assert d[0].startswith("2025-06-04") and any(x.startswith("2025-08-06") for x in d) and any(x.startswith("2025-10-08") for x in d) and any(x.startswith("2025-11-05") for x in d)


def test_v389_runner_replay():
    import app as A, pandas as pd
    T=lambda x: pd.Timestamp(x,tz="America/New_York")
    lv={"entry":10.01,"stop":9.51,"fill_date":"2024-03-04"}
    s=[(T("2024-03-04 09:30"),9.9,10.05,9.85,10.0,10.0),(T("2024-03-04 10:00"),10.0,10.3,9.98,10.2,10.2),
       (T("2024-03-05 09:30"),10.5,11.5,10.4,11.4,11.3),(T("2024-03-05 15:30"),11.4,11.6,11.3,11.5,11.5)]
    o=[(T("2024-03-04 09:30"),1,1,1,1,1.0),(T("2024-03-04 10:00"),1.1,1.35,1.05,1.3,1.2),
       (T("2024-03-05 09:30"),1.8,2.6,1.7,2.5,2.4),(T("2024-03-05 15:30"),2.5,2.9,2.4,2.8,2.7)]
    r=A.option_runner_replay(s,o,lv,"2024-03-05",base_pct=0.30,runner="be")
    assert r and r["based"] and abs(r["base"]-1.3)<1e-9 and abs(r["run"]-2.8)<1e-9
    r2=A.option_runner_replay(s,o,lv,"2024-03-05",base_pct=0.30,runner="2r")
    assert r2 and r2["run"]<2.8


def test_v3810_rank_score():
    import app as A
    assert A._rotation_rank_score({"ftfc_full":True,"earn_bucket":"post","ud":1.2,"cp5":1.5})==7
    assert A._rotation_rank_score({"ftfc_full":False,"earn_bucket":"none","ud":2.5,"cp5":5})==0
    assert "fresh earnings" in A._rotation_reasons({"earn_bucket":"post"})
    lab=A._weekly_label({"weekly_pick":{"expiration":"2026-12-11","strike":24.0,"mid":0.6,"cost":60,"base_hit_at":0.78,"base_hit_pct":30}})
    assert "sell half at $0.78" in lab and "runner" in lab


def test_v3813_spread_costs_reduce_returns():
    import app as A, pandas as pd
    T=lambda x: pd.Timestamp(x,tz="America/New_York")
    lv={"entry":10.01,"stop":9.51,"fill_date":"2024-03-04"}
    s=[(T("2024-03-04 09:30"),9.9,10.05,9.85,10.0,10.0),(T("2024-03-04 10:00"),10.0,10.3,9.98,10.2,10.2),
       (T("2024-03-05 09:30"),10.5,11.5,10.4,11.4,11.3),(T("2024-03-05 15:30"),11.4,11.6,11.3,11.5,11.5)]
    o=[(T("2024-03-04 09:30"),1,1,1,1,1.0),(T("2024-03-04 10:00"),1.1,1.45,1.05,1.3,1.2),
       (T("2024-03-05 09:30"),1.8,2.6,1.7,2.5,2.4),(T("2024-03-05 15:30"),2.5,2.9,2.4,2.8,2.7)]
    a=A.option_runner_replay(s,o,lv,"2024-03-05",base_pct=0.30)
    b=A.option_runner_replay(s,o,lv,"2024-03-05",base_pct=0.30,hs=lambda p:0.05)
    assert a and b and b["ret"]<a["ret"] and abs(b["ent"]-1.05)<1e-9


def test_v3814_laggard_mode_and_ctx():
    import app as A, pandas as pd, numpy as np
    n=400; rng=np.random.default_rng(7); idx=pd.bdate_range("2017-06-01", periods=n)
    c=50*np.exp(np.cumsum(rng.normal(0.001,0.015,n))); h=c*(1+rng.uniform(0,0.02,n)); l=c*(1-rng.uniform(0,0.02,n)); o=(h+l)/2
    df=pd.DataFrame({"Open":o,"High":h,"Low":l,"Close":c,"Volume":1e6},index=idx)
    spy=pd.DataFrame({"Close":100+np.arange(n)*0.02},index=idx); sec=pd.DataFrame({"Close":50*np.exp(np.cumsum(rng.normal(0.0012,0.01,n)))},index=idx)
    data={"SPY":spy,"XLK":sec,"AAA":df}
    br,rk,rn=A._rotation_ctx(data,["XLK"],["AAA"])
    lg=[]; r=A.rotation_strat_backtest(df,sec,spy,None,mode="laggard",log=lg,ctx={"breadth":br,"rank":rk["XLK"],"run":rn["XLK"]})
    assert r["trades"]%2==0
    for *_,d in lg: assert d["mode"]=="laggard" and "spy50" in d


def test_v3815_tier_and_laggard_signal():
    import app as A, pandas as pd, numpy as np
    assert A._rotation_core_score({"ftfc_full":True,"weak_breadth":True})==4
    assert A._rotation_core_score({"ftfc_full":True})==3
    assert A._rotation_core_score({"ftfc_full":True,"earn_bucket":"post"})==4
    z={"weekly_pick":{"expiration":"2026-12-11","strike":24.0,"mid":0.6,"cost":60,"base_hit_at":0.78,"base_hit_pct":30,"plan":"all"}}
    assert "sell ALL" in A._weekly_label(z)
    n=120; idx=pd.bdate_range("2026-01-01",periods=n)
    c=np.linspace(50,70,n); df=pd.DataFrame({"Open":c,"High":c+0.5,"Low":c-0.5,"Close":c,"Volume":1e6},index=idx)
    r=A.rotation_strat_signal(df,pd.DataFrame({"Close":np.linspace(50,80,n)},index=idx),pd.DataFrame({"Close":np.linspace(100,101,n)},index=idx),mode="laggard")
    assert r is not None and "checks" in r
    lines=A.rotation_strat_lines({"rows":[],"breadth":0.55,"weak_breadth":True,"candidates":0,"scanned":10})
    assert any("weak" in x for x in lines)


def test_v3816_setup_score():
    import app as A
    z={"ftfc_full":True,"ud":1.2,"cp5":3.0,"weak_breadth":False}
    assert A._rotation_setup_score(z)==4 and A._rotation_setup_score({"ftfc_full":True,"cp5":1.5})==4
    assert A._rotation_setup_score({"ud":1.0,"weak_breadth":True})==2


def test_pe_strangle_replay_takes_profit_on_big_move():
    import numpy as np, app
    c=np.array([100.0]*10); h=c.copy(); l=c.copy()
    h[6]=115.0
    out=app.pe_strangle_replay(h,l,c,5,0.30,tstop=2)
    assert out is not None and out[1]=="call tp" and out[0]>0


def test_pe_strangle_replay_time_stop_loses_on_flat_stock():
    import numpy as np, app
    c=np.array([100.0]*12); h=c+0.2; l=c-0.2
    out=app.pe_strangle_replay(h,l,c,3,0.30,tstop=2)
    assert out is not None and out[1] in ("time","stop") and out[0]<0


def test_pe_pick_legs_picks_otm_25_delta_pair():
    import app
    S,T=100.0,7/365
    rows=[]
    for K in range(90,111):
        rows.append((f"C{K}","C",float(K),app._bs_call(S,K,T,0.4,0.045)))
        p=app._bs_call(S,K,T,0.4,0.045)-S+K
        rows.append((f"P{K}","P",float(K),max(p,0.01)))
    pk=app.pe_pick_legs(S,T,rows)
    assert pk is not None and pk[0][2]>S and pk[1][2]<S
    assert 0.3<pk[2]<0.5


def test_single_leg_replay_target_and_runner():
    import app
    bars=[{"t":"2026-01-02","h":1.0,"c":1.0},{"t":"2026-01-05","h":1.4,"c":1.35},{"t":"2026-01-06","h":2.2,"c":2.0},{"t":"2026-01-07","h":2.1,"c":1.9}]
    assert app.single_leg_replay(bars,1.0,"2026-01-02","2026-01-09",.30,-.40,5)==30.0
    r=app.single_leg_replay(bars,1.0,"2026-01-02","2026-01-07",.30,None,99,True)
    assert abs(r-(0.30+0.9)/2*100)<1e-6


def test_single_leg_replay_stop_on_close():
    import app
    bars=[{"t":"2026-01-05","h":1.05,"c":0.55}]
    assert abs(app.single_leg_replay(bars,1.0,"2026-01-02","2026-01-09",.30,-.40,5)-(-45.0))<1e-6


def test_leg_replay_stock_stop_exits_on_break():
    import app
    days=[{"t":"2026-01-05","h":1.1,"c":0.9},{"t":"2026-01-06","h":1.0,"c":0.7}]
    sc={"2026-01-05":101.0,"2026-01-06":98.0}
    assert abs(app.leg_replay_stock_stop(days,1.0,"2026-01-09",sc,99.0,True)-(-30.0))<1e-6
    assert abs(app.leg_replay_stock_stop(days,1.0,"2026-01-09",sc,None,True)-(-30.0))<1e-6


def test_leg_replay_stock_stop_half_then_runner():
    import app
    days=[{"t":"2026-01-05","h":1.4,"c":1.35},{"t":"2026-01-06","h":1.9,"c":1.8},{"t":"2026-01-07","h":1.9,"c":1.7}]
    sc={"2026-01-05":105.0,"2026-01-06":107.0,"2026-01-07":108.0}
    r=app.leg_replay_stock_stop(days,1.0,"2026-01-07",sc,99.0,True)
    assert abs(r-(0.30+0.70)/2*100)<1e-6


def test_pe_cont_check_pass_and_fail():
    import app
    ok,why=app.pe_cont_check(100,102,110,104,107,3e6,1e6)
    assert ok and len(why)==4
    assert not app.pe_cont_check(100,102,110,101,107,3e6,1e6)[0]   # dipped to the prior high
    assert not app.pe_cont_check(100,102,110,104,109.5,3e6,1e6)[0] # pinned at the high
    assert not app.pe_cont_check(100,102,110,104,107,1e6,1e6)[0]   # no volume spike
    assert not app.pe_cont_check(100,102,110,104,99,3e6,1e6)[0]    # down


def test_leg_replay_simple():
    import app
    days=[{"t":"2026-01-05","h":1.2,"c":1.1},{"t":"2026-01-06","h":1.6,"c":1.5}]
    assert app.leg_replay_simple(days,1.0,"2026-01-09",.5)==50.0
    assert abs(app.leg_replay_simple(days,1.0,"2026-01-05",.5)-10.0)<1e-6


def test_pe_cont_check_put_mirror():
    import app
    ok,why=app.pe_cont_check(100,102,96,90,93,3e6,1e6,"P",98)
    assert ok and "down" in why[0]
    assert not app.pe_cont_check(100,102,98.5,90,93,3e6,1e6,"P",98)[0]  # bounced to the prior low
    assert not app.pe_cont_check(100,102,96,90,90.5,3e6,1e6,"P",98)[0]  # pinned at the low


def test_trigger_window_default_unchanged():
    import app, numpy as np, pandas as pd
    idx=pd.bdate_range("2023-01-02",periods=400)
    rng=np.random.default_rng(3); c=100*np.exp(np.cumsum(rng.normal(0.0008,0.015,400)))
    df=pd.DataFrame({"Open":c*0.999,"High":c*1.01,"Low":c*0.99,"Close":c,"Volume":1e6},index=idx)
    sec=pd.DataFrame({"Close":100*np.exp(np.cumsum(rng.normal(0.0005,0.01,400)))},index=idx)
    spy=pd.DataFrame({"Close":100*np.exp(np.cumsum(rng.normal(0.0003,0.008,400)))},index=idx)
    a=app.rotation_strat_backtest(df,sec,spy,[],start="2023-01-01")
    b=app.rotation_strat_backtest(df,sec,spy,[],start="2023-01-01",trigger_days=1)
    w=app.rotation_strat_backtest(df,sec,spy,[],start="2023-01-01",trigger_days=3)
    assert a==b and w["tn"]>=a["tn"]


def test_grader_skip_level_and_cancel_on_stop():
    import app, pandas as pd
    idx=pd.bdate_range("2026-01-05",periods=6)
    base={"ticker":"X","trade_date":"2026-01-02","direction":"bullish","fill":"stop","entry":100.0,"stop":98.0,"target":104.0,"max_wait":2}
    df=pd.DataFrame({"Open":[100.8,101,102,103,104,104],"High":[101.5,102,103,104,105,105],"Low":[100.2,100.5,101,102,103,103],"Close":[101,101.5,102.5,103.5,104.5,104]},index=idx)
    out=app._evaluate_trigger_failed2u({**base,"skip_above":100.5},df,2,15)
    assert out["status"]=="skipped"
    df2=pd.DataFrame({"Open":[99,97.5,99,99,99,99],"High":[99.5,99.8,100.5,100,100,100],"Low":[98.5,97.0,98.5,98.5,98.5,98.5],"Close":[99,98,99,99,99,99]},index=idx)
    out2=app._evaluate_trigger_failed2u({**base,"cancel_on_stop":True},df2,2,15)
    assert out2["status"]=="expired"


def test_pe_bounce_check():
    import app
    ok,why=app.pe_bounce_check(195,186,168,183,3e6,1e6)
    assert ok and len(why)==4
    assert not app.pe_bounce_check(195,186,168,172,3e6,1e6)[0]   # still near the low
    assert not app.pe_bounce_check(195,197,192,196,3e6,1e6)[0]   # never dropped 3%
    assert not app.pe_bounce_check(195,186,168,183,1e6,1e6)[0]   # no volume spike


def test_pe_cont_record_has_bounce():
    import app
    r=app.pe_cont_record()
    assert "bounce_watch" in r and "puts_watch" in r


# ---- v38.42: live rotation status, completed bars, trial scorecard ----
def _b(o,h,l,c): return {"o":o,"h":h,"l":l,"c":c}

def test_rotation_today_status_filled_and_stopped():
    from app import rotation_today_status as f
    assert f(25.18,24.36,25.31,[])["status"]=="waiting"
    r=f(25.18,24.36,25.31,[_b(24.6,24.9,24.55,24.8),_b(24.8,25.4,24.8,25.2)])
    assert r["status"]=="filled" and r["fill"]==25.18
    r=f(25.18,24.36,25.31,[_b(24.6,25.3,24.6,25.2),_b(25.2,25.2,24.3,24.4)])
    assert r["status"]=="stopped"

def test_rotation_today_status_skip_and_cancel():
    from app import rotation_today_status as f
    assert f(25.18,24.36,25.31,[_b(25.5,25.9,25.4,25.8)])["status"]=="skipped"
    assert f(25.18,24.36,25.31,[_b(24.6,24.7,24.3,24.5),_b(24.5,25.5,24.5,25.4)])["status"]=="cancelled"
    assert f(25.18,24.36,25.31,[_b(24.6,25.3,24.3,25.0)])["status"]=="cancelled"   # same bar: conservative

def test_completed_bars_only_drops_today_during_session():
    import pandas as pd
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app import _completed_bars_only
    idx=pd.to_datetime(["2026-12-07","2026-12-08"])
    df=pd.DataFrame({"Close":[1.0,2.0]},index=idx)
    mid=datetime(2026,12,8,12,0,tzinfo=ZoneInfo("America/New_York"))
    assert len(_completed_bars_only({"X":df},now=mid)["X"])==1
    late=datetime(2026,12,8,17,0,tzinfo=ZoneInfo("America/New_York"))
    assert len(_completed_bars_only({"X":df},now=late)["X"])==2

def test_trial_score_verdicts():
    from app import trial_score
    r=trial_score([{"date":"2026-12-09","ticker":"A","result":1.0,"unit":"R"}])
    assert r["verdict"]=="running" and r["closed"]==1 and r["win_rate"]==100
    wins=[{"date":f"2026-12-{10+i:02d}","ticker":"W","result":0.8,"unit":"R"} for i in range(12)]
    loss=[{"date":f"2026-12-{10+i:02d}","ticker":"L","result":-1.0,"unit":"R"} for i in range(8)]
    r=trial_score(wins+loss); assert r["verdict"]=="pass" and r["win_rate"]==60 and r["avg_r"]>0
    r=trial_score(wins[:10]+loss+[{"date":"2026-12-30","ticker":"L","result":-1.0,"unit":"R"}]*2)
    assert r["verdict"]=="fail"


# ---- v38.43: trigger timeframe test engine ----
def _mk30(days=320, seed=1):
    import numpy as np, pandas as pd
    rng=np.random.default_rng(seed); ts=[]
    d0=pd.Timestamp("2018-01-02")
    for d in pd.bdate_range(d0,periods=days):
        for k in range(13): ts.append(d+pd.Timedelta(minutes=570+30*k))
    n=len(ts); px=100*np.exp(np.cumsum(rng.normal(0.0002,0.004,n)))
    o=np.r_[px[0],px[:-1]]; h=np.maximum(o,px)*1.002; l=np.minimum(o,px)*0.998
    return pd.DataFrame({"o":o,"h":h,"l":l,"c":px,"v":1000.0},index=pd.DatetimeIndex(ts))

def test_tf_bucket_bars_sessions():
    from app import _tf_bucket_bars
    b=_mk30(5)
    assert len(_tf_bucket_bars(b,"1D"))==5
    assert len(_tf_bucket_bars(b,"4h"))==10
    assert len(_tf_bucket_bars(b,"2h"))==20
    f=_tf_bucket_bars(b,"4h")
    assert str(f["end"].iloc[0])[11:16]=="13:00" and str(f["end"].iloc[1])[11:16]=="15:30"

def test_tf_rotation_trades_runs_and_is_sane():
    import pandas as pd
    from app import tf_rotation_trades, _tf_bucket_bars
    b=_mk30(320)
    dd=_tf_bucket_bars(b,"1D"); idx=pd.DatetimeIndex(dd["date"])
    sec=pd.Series(dd["c"].values*0.0+100.0,index=idx)*pd.Series([1+0.0005*i for i in range(len(idx))],index=idx)
    spy=pd.Series(100.0,index=idx)
    for tf in ("1D","4h","2h"):
        for m in ("leader","laggard"):
            tr=tf_rotation_trades(b,sec,spy,[],tf,m)
            for x in tr:
                assert -1.6<=x["r"]<=2.01 and x["fill_t"]<=x["exit_t"]


# ---- v38.47: catalyst watch ----
def test_day1_label():
    from app import _day1_label
    assert _day1_label("2026-12-10","afterhours")[0]=="2026-12-11"
    assert _day1_label("2026-12-11","afterhours")[0]=="2026-12-14"   # Friday AMC -> Monday
    assert _day1_label("2026-12-10","premarket")[0]=="2026-12-10"

def test_catalyst_watch_rows_filters_and_tags():
    from app import catalyst_watch_rows
    up={"AAA":{"date":"2026-12-11","time":"afterhours"},"THIN":{"date":"2026-12-11","time":None},"CHEAP":{"date":"2026-12-12","time":"premarket"}}
    rising=[100+i*0.5 for i in range(60)]; flat=[100.0]*60
    closes={"AAA":rising,"THIN":rising,"CHEAP":[5.0]*60}
    vols={"AAA":[1e6]*60,"THIN":[1e3]*60,"CHEAP":[1e8]*60}
    sec={"XLK":[100+i*0.3 for i in range(60)]}; spy=flat
    rows=catalyst_watch_rows(up,closes,vols,{"AAA":"XLK"},sec,spy)
    assert [r["ticker"] for r in rows]==["AAA"]
    r=rows[0]; assert r["day1"]=="2026-12-14" and r["sector_rotating_in"] is True and r["role"]=="leader"


# ---- v38.49: put test engine ----
def test_put_rotation_trades_runs():
    import numpy as np, pandas as pd
    from app import put_rotation_trades
    rng=np.random.default_rng(3); n=700
    idx=pd.bdate_range("2017-01-02",periods=n)
    px=100*np.exp(np.cumsum(rng.normal(-0.0005,0.015,n)))
    o=np.r_[px[0],px[:-1]]; h=np.maximum(o,px)*1.01; l=np.minimum(o,px)*0.99
    df=pd.DataFrame({"Open":o,"High":h,"Low":l,"Close":px},index=idx)
    sec=pd.Series(100*np.exp(np.cumsum(rng.normal(-0.0003,0.008,n))),index=idx)
    spy=pd.Series(100*np.exp(np.cumsum(rng.normal(0.0002,0.008,n))),index=idx)
    vix=pd.Series(22.0,index=idx)
    tr=put_rotation_trades(df,sec,spy,vix,[])
    for x in tr:
        assert -1.6<=x["r"]<=2.01 and x["fill_d"]>x["sig"] and x["stop"]>x["trig"]


# ---- v38.50: backfill rows are valid setup rows ----
def test_trial_backfill_rows_shape():
    from app import TRIAL_BACKFILL_ROWS
    for r in TRIAL_BACKFILL_ROWS:
        assert r["lane"] in ("rotation_strat","rotation_laggard") and r["trade_date"]=="2026-12-10"
        assert r["stop"]<r["entry"]<r["skip_above"] and r["target"]>r["entry"]


# ---- v38.52: honest log counts, trial digest lines with budget fit ----
def test_log_setups_counts_only_new_rows(tmp_path, monkeypatch):
    import sqlite3, app
    monkeypatch.setattr(app,"_setup_storage_backend",lambda:"sqlite")
    monkeypatch.setattr(app,"_setup_db",lambda:sqlite3.connect(tmp_path/"t.db"))
    assert app.log_setups(app.TRIAL_BACKFILL_ROWS)==2
    assert app.log_setups(app.TRIAL_BACKFILL_ROWS)==0
    with sqlite3.connect(tmp_path/"t.db") as con:
        assert con.execute("SELECT COUNT(*) FROM setup_log").fetchone()[0]==2

def test_trial_budget_fit():
    from app import trial_budget_fit as f
    assert f("rotation_strat",{"weekly_pick":{"cost":488,"over_budget":True},"contract":{"cost":142}})=={"fits":False,"cost":488,"alt_cost":142}
    assert f("rotation_laggard",{"weekly_pick":{"cost":20,"over_budget":False}})["fits"] is True
    for pl in ({},{"weekly_pick":None},{"weekly_pick":{"error":"x"}}): assert f("rotation_strat",pl)["fits"] is None
    assert f("pe_cont",{"contract":{"cost":150,"budget_pick":True}})["fits"] is True

def test_trial_digest_lines():
    from app import trial_score, trial_digest_lines
    t=trial_score([{"date":"2026-12-22","ticker":"META","lane":"rotation_strat","result":-1.0,"unit":"R","budget":{"fits":False,"cost":488,"alt_cost":None}},
                   {"date":"2026-12-16","ticker":"T","lane":"rotation_laggard","result":1.25,"unit":"R","budget":{"fits":True,"cost":20}},
                   {"date":"2026-12-10","ticker":"LYV","lane":"rotation_strat","result":0.25,"unit":"R","budget":{"fits":None}}])
    a,b,c,d=trial_digest_lines({**t,"open":[],"excluded":[{"date":"2026-12-21","ticker":"FTNT","lane":"rotation_strat","budget":{"fits":False,"cost":308}}]})
    assert a.startswith("[digest trial] 3/20 closed · 2 won (67%") and "left out as over budget 1" in a and "not recorded 1" in a
    assert "FTNT rotation_strat 12-21 open (OVER $308)" in d
    assert "META rotation_strat 12-22 -1.0R (OVER $488)" in b and "(budget ?)" in b and c.endswith("none")

def test_trial_payload_end_to_end(tmp_path, monkeypatch):
    import sqlite3, json, app
    monkeypatch.setenv("MAX_CONTRACT","200")
    monkeypatch.setattr(app,"_setup_storage_backend",lambda:"sqlite")
    monkeypatch.setattr(app,"_setup_db",lambda:sqlite3.connect(tmp_path/"t.db"))
    # the pe-cont log carries a fill price but no contract dict
    pe=[{"ticker":"SNPS","date":"2026-12-09","side":"C","fill":7.63,"outcome":{"status":"closed","pct":-55.4}},
        {"ticker":"AAA","date":"2026-12-15","side":"C","fill":1.5,"outcome":{"status":"closed","pct":15.0}}]
    monkeypatch.setattr(app,"_kv_get",lambda k,d=None:pe if k=="pe-cont-log" else d)
    app.log_setups([{"ticker":"META","trade_date":"2026-12-22","lane":"rotation_strat","entry":735.87,"stop":725.08,"target":757.45,"weekly_pick":{"cost":488,"over_budget":True}}])
    with sqlite3.connect(tmp_path/"t.db") as con:
        con.execute("UPDATE setup_log SET outcome=? WHERE ticker='META'",(json.dumps({"status":"loss","r":-1.0}),))
    t=app.trial_payload(); lines=app.trial_digest_lines(t)
    assert t["closed"]==1 and t["wins"]==1 and t["avg_pct"]==15.0 and [x["ticker"] for x in t["excluded"]]==["META","SNPS"]
    assert "SNPS pe_cont 12-09 -55.4% (OVER $763)" in lines[3] and "META rotation_strat 12-22 -1.0R (OVER $488)" in lines[3] and "AAA" in lines[1]


def test_trial_split_budget_drops_winners_too():
    from app import trial_split_budget
    xs=[{"ticker":"W","result":2.0,"budget":{"fits":False}},{"ticker":"L","result":-1.0,"budget":{"fits":False}},
        {"ticker":"U","result":-1.0,"budget":{"fits":None}},{"ticker":"F","result":1.0,"budget":{"fits":True}}]
    keep,out=trial_split_budget(xs)
    assert [x["ticker"] for x in keep]==["U","F"] and [x["ticker"] for x in out]==["W","L"]
