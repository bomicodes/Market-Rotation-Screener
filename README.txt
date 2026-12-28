v38.53 (2026-12-27) - trial counts only trades that fit the budget
- Any trade whose suggested contract was over the budget when logged is left out of the trial, win or lose,
  open or closed. It is still listed ("left out"). Trades with no recorded contract cost still count.
- Post-earnings trades use fill x 100 as the cost; their log never carried the over-budget flag.

v38.52 (2026-12-27) - trial scorekeeping
- log_setups counts only rows really added. The 12/10 backfill logged "added 2" every night although the
  database ignored the duplicates; no trade was ever counted twice.
- The digest prints the trial score, plus each trade's result and whether its suggested contract fit the
  budget when logged ([digest trial], [digest trial closed], [digest trial open]). Trial rules are unchanged.

v38.51 (2026-12-14) - trial grades the lane's plan
- The trial scorecard uses the half-at-+0.5R-then-break-even result ("pbe") for rotation trades, which is the
  lane's plan, instead of the all-or-nothing stop/2R grade (LYV: half sold 12/11, runner stopped at break-even 12/14).

v38.50 (2026-12-11) - nightly board built on final bars; session logging
- dl_ohlcv_bulk cache key includes the session phase (open/closed), so the nightly never reuses a download taken
  during market hours. On 12/10 the nightly board came from a ~3:45 pm snapshot and missed LYV (A+) and TMUS.
- /api/rotation-strat logs the board during the session too (every 30 min, deduped), signal date = last completed bar.
- Backfill of the two missed 12/10 setups (LYV rotation_strat, TMUS rotation_laggard), idempotent; cache rotstrat-v3850.

v38.49 (2026-12-10) - put test (log only; user: "How come this doesn't find puts" -> "Yes")
- /api/backtest/puts/print (workflow kind=puts): mirror of the rotation rule (sector rotating out, weak stock, 2D-1 or
  failed 2U, sell-stop under the low, 2 sessions, 0.5% skip, cancel on stop, half +0.5R then BE, 2R, 15 sessions,
  out before earnings). Split by Risk-Off (SPY < 50d and VIX > 20). Real OPRA replay 2024-03+ on a ~3% OTM weekly
  put (all out +30% / half +30% + BE runner). Log [put ...].

v38.48 (2026-12-10) - post-earnings lane: under-budget call (user: "Yes make the change!")
- When the ~0.30-delta weekly call costs more than MAX_CONTRACT, the 2:00 pm scan picks the highest-delta call
  under the budget (delta >= 0.10, spread <= 10% of mid), same expiry. Backtest [pexB]: 76% win, +31.7% net (n 38).
- Card note (yellow) shows the swap; red "skip" note when nothing fits. Log tag (UNDER-BUDGET CALL) / (OVER BUDGET, skip).
- Trial scorecard ignores post-earnings setups with nothing buyable under the budget.

v38.47 (2026-12-10) - catalyst trader upgrades (user: "Do 1,2,3")
- Post-earnings 2:00 pm scan checks every recent reporter (cap 450), not the top 80 by market cap.
- peexec backtest adds [pexB] lines: when the ~0.30-delta call is over MAX_CONTRACT, the highest-delta call under
  the budget (delta >= 0.10) at the same 3:30 ET entry; plus the "everything you could buy" result by year.
- Catalyst watch: earnings in the next 10 sessions for liquid names (>= $10, $20M/day), day-1 date, sector,
  sector rotating in, leader/laggard tag. Nightly stage "catalyst watch" -> KV catalyst-watch, /api/catalyst-watch,
  Tonight panel, digest [digest catalysts]. Planning only, no new signal.

v38.43 (2026-12-08) - trigger timeframe test (log only)
- /api/backtest/tf/print (workflow kind=tf, tf_small = 10 names): daily rotation filter, STRAT trigger on 1D / 4h / 2h
  candles, identical 30-min fills and exits (2-session buy-stop, 0.5% skip, cancel on stop, half +0.5R then BE, 2R,
  15 sessions, out before earnings). Log [tf ...].

v38.42 (2026-12-08) - 20-trade trial + rotation signals on completed bars only
- Rotation board no longer reads today's half-formed daily bar during the session (before 16:00 ET).
  Midday, the board is last night's board (what gets logged), not new intraday signals.
- Each board row gets a live status during the session (5-min bars): waiting / filled / stopped /
  skipped (opened past the skip level) / cancelled (stop traded first). Shown on the cards and the digest.
- New /api/trial + "20-trade trial" panel on Tonight: rotation leaders/laggards (R) + post-earnings late
  calls (option %), from 2026-12-08 signals. Pass = 55%+ winners and a positive average after 20 closed.
- Page stripped to the two tested lanes: Accum/Dist, Earnings, Catalysts tabs and the Tools menu hidden.

v38.41
- Post-earnings scan adds watch-only BOUNCE cards: day 1 dropped >=3% below the pre-report close, recovered into the top 40% of the day's range, volume >=1.2x by 3 pm; ~0.30-delta weekly call shown, no buy plan; logged as kind=bounce and graded nightly with its own record (page header, digest).

v38.40
- Fix: the 2:00 pm post-earnings scan crashed on 12/3 on a class-share ticker (BF-B). Symbols are mapped to Alpaca's dot form and a failing batch retries one symbol at a time.

v38.38
- Ticker strangle study (workflow kind=tks, log [tks ...]): TSM/COST monthly sales-revenue + earnings; buy-before-sell-before, hold-through, buy-after; 25- and 10-delta; how often +100/+300/+500% was reachable.

v38.37
- Post-crush IV re-expansion test (workflow kind=pcrush, log [pcr ...]): buy at the earnings day-1 close (14-24 day expiry), hold 2/5/10 sessions; straddle / strangle / single leg; IV re-expansion and crush depth; Costco held into the next monthly sales release.

v38.36
- Pre-event IV run-up test on real OPRA prices (workflow kind=ivrun, log [ivr ...]): straddles/strangles bought 3/5/10 sessions before earnings or Costco monthly sales, sold at the close before the release.

v38.35
- Rotation lane: 2-session trigger window (cancel if the stop trades first) and a skip level (open >0.5% past the trigger). Cards and digest show 'Skip if it opens above $X'; yesterday's untriggered signals carry over as 'Day 2 of 2' (not logged twice). Logged rows: max_wait 2, cancel_on_stop, skip_above; the grader honors them. Cache rotstrat-v3835.

v38.34
- rotation_strat_backtest(trigger_days=N): buy-stop live N sessions, cancelled if the stop trades first (default 1 = unchanged). Trade-frequency + trigger-window study (workflow kind=freq, log [fq ...]).

v38.33
- Rotation backtest prints [bt gap] lines: results by how far the fill opened past the buy-stop trigger, and skip-if-gapped rules.

v38.32
- Tonight cleaned up: only the backtested lanes. Hidden: old idea cards and the Focus box (#v32Cards), the Focus/All filters, and the old strangle side panel. Track record box lists only rotation leaders/laggards and index pullback. Old lanes still log in the background.

v38.31
- Removed the old Top Setups and Speculative Signals panels from the Rotation view (hidden; the data still loads for other code). Their scores were never backtested.

v38.30
- Fix: the rotation payload now carries the last close (v38.20 put it in the wrong scan), so rotation cards show the 'now' marker on the price bar and how far the trigger is. Cache rotstrat-v3830.

v38.29
- Post-earnings continuation lane adds watch-only puts (the mirror setup: down day 1, bounce held below the prior-day low, off the low). Shown as gray WATCH PUT cards with no buy plan, logged with side P and graded nightly; calls and watch puts have separate records (page header, digest).

v38.28
- Post-earnings strangle test with the late-day entry and per-leg base-hit exits (workflow kind=pestr), vs the single leg in the day-1 direction. Server log only.

v38.27
- Executable-entry test mirrored for puts (workflow kind=peexec_puts): down day 1, bounce held below the prior-day low, off the low; ~0.30-delta weekly put.

v38.26
- Live lane: post-earnings continuation calls. Late-day scan at ~15:00 ET on trading days (watchdog; also GET /api/pe-cont/print): day-1 names that are up vs the pre-report close, low held above the prior-day high, off the high, volume >=1.2x a normal day by 3 pm; ~0.30-delta weekly call (first Friday 6-12 days out); plan half at +30%, runner stop at fill, out the day before expiry. KV pe-cont-latest / pe-cont-log, Render log [pe-late], nightly grading, digest [digest pe-cont], Tonight panel. /api/pe-cont.

v38.25
- Post-earnings continuation calls, executable entries on real OPRA 30-min bars (/api/backtest/peexec/print, workflow kind=peexec): day-1 3:30 ET, day-2 open, day-2 limit at the day-1 closing premium, day-2 3:30 ET if green. Server log only.

v38.24
- Post-earnings pullback -> next-day reversal test on real OPRA (/api/backtest/pepull/print, workflow kind=pepull): entries at the day-1 close, the day-2 close (if confirmed) and a day-2 buy-stop past the day-1 extreme (30-min bars), with and without a day-1 low stock stop; slices by support touched, close location and year. Server log only.

v38.23
- Post-earnings single-leg test on real OPRA prices (/api/backtest/pedir/print, workflow kind=pedir): reversal vs continuation weekly calls/puts bought at the day-1 close, sliced by day-1 move vs the pre-report straddle (expected move), IV crush, close location and direction. Server log only.

v38.22
- Post-earnings strangles on real OPRA prices since 2024 (/api/backtest/pereal/print, workflow kind=pereal): ~25-delta legs picked by implied delta from a strike ladder at the day-1 close, graded with the live grade_strangle; spread sensitivity, real IV vs realized vol, slices by day-1 move size, spike, grade, cost. Server log only.

v38.21
- Post-earnings move study (/api/backtest/pe/print, workflow kind=pe): calendar-vs-volume-spike check, moves after the day-1 close vs normal days, modeled 1-week 25-delta strangle with the lane's rules at three IV assumptions, slices by follow-through grade / day-1 size / close, per-ticker history, and the next 14 days of reporters. Server log only.

v38.20
- Tonight: rotation setup cards now use the same card layout as the other trades (ticker + grade badge, status, price ladder with the current price, flow/walls, contract box with the premium plan, Chart button, plan details). Call wall inside +1R is flagged. Payload adds the last close.

v38.19 — Tonight page: "Rotation setups · backtested lane" panel at the top of Tonight's plan (A+ / watch leaders and
laggards with buy-stop, stop, levels, score reasons, walls, flow, sell-by and the weekly contract plan) from /api/rotation-strat.

v38.18 — after the out-of-sample test: leaders A+ = score 4+ (FTFC 3, quiet volume 1, weak breadth 1, uncrowded calls 1,
fresh earnings 1 instead of 2); laggards have no grade (all equal, sell all at +30%).

v38.17 — out-of-sample universe (ROTATION_OOS_LIST, ~120 liquid S&P 500 names never used for tuning) for the stock and
options backtests (?universe=oos; workflow kind rotation_oos / options_oos), with A+/A/watch tier splits.

v38.15 — rotation lane: A+ tier (tier score 4+: FTFC 3, fresh earnings 2, quiet volume 1, weak breadth 1) vs watch;
market breadth (share of the scanned universe above its 50-day) with +1 when <=60%; a laggard lane (2+ pts behind its sector,
below its RS average, above its 50-day, sector rotating in; 2D or 2D-1 entry; sell ALL at +30%), logged as lane rotation_laggard.
Stock backtest print adds a 2024+ sector-rank check.

v38.14 — round 6 research: rotation backtest gains a laggard mode (2+ pts behind its sector, below its RS average,
above its 50-day, sector rotating in; 2D or 2D-1 entry) and logs market weather (SPY vs 50/200-day, breadth of the list
above the 50-day) and sector strength (rank among SPDRs, sessions rotating in); stock and options prints split by A+ score,
weather, sector rank/timing and laggard vs leader.

v38.12 — rotation lane weekly pick moves ~3% out of the money (OTM_PCT, default 0.03). v38.11: backtest of first strike vs
~3% vs ~6% OTM weeklies.

v38.10 — rotation lane: ranked by FTFC (3), a fresh earnings report (2), quiet 20d volume (1) and uncrowded calls (1);
weekly OTM contract pick (first strike at/above the entry, 7-16 DTE) with the base-hit + runner plan (sell half at +30% of the
fill via BASE_HIT_PCT, runner on a break-even stop to the day before expiration); product/investor/sales events inside the hold
set a sell-by date. v38.9: options backtest of base hit + runner exits.

v38.8 — catalyst/positioning research: stock backtest split by earnings timing (post-report, run-up into a report, none),
20-day up/down volume (accumulation) and FTFC; options backtest adds call/put volume and call-volume acceleration in the 5 days
before the signal (2024+); event study (/api/backtest/events/print) for earnings run-ups vs post-earnings continuation/reversal,
Costco monthly sales and Ford sales releases (dated from news headlines), investor/analyst days and product events.

v38.7 — rotation setups carry VP room (R to the nearest 60-day POC / value-area high / high-volume node above the entry)
and the 7-35 DTE call/put walls (call wall distance in R); shown in the digest, logged and sliced ("room", "cwall") to build a
live record. Stock backtest adds VP-room filters; options backtest (weekly OTM) adds whole-position exits at stock +0.5R/+1R
and at premium +30/+50/+100%, split by VP room and FTFC.

v38.6 — rotation STRAT lane ranks setups with full timeframe continuity (close above the day, week, month and quarter
opens) first and shows "FTFC full / partial" in the digest; logged as ftfc_full and sliced in win_rate_slices. The stock and
options backtests now report results with vs without FTFC. v38.5/38.5.1: options-premium backtest (weekly vs monthly calls).

v38.4 — rotation STRAT lane: if earnings fall inside the 15-day hold, the setup carries a SELL BY date (close of the
session before the report) and grading caps the hold there; skipped only if the report is on the entry day or the next.
Backtest (65 stocks, 2018+, server replay): hold through +$155k, skip +$164k, sell before +$184k. Backtest engine now
uses TradingView's intrabar path (v38.3.1) and has an exit-before-earnings mode (v38.3.2).

v38.3 — server-side replay of the rotation STRAT rules on split-adjusted Yahoo bars, with and without an earnings filter (skip a
signal if a report falls within the next 16 sessions; Yahoo + Nasdaq dates). GET /api/backtest/rotation/print (public trigger, log only).

v38.2 — each rotation STRAT setup carries the free options-flow read (opening-size prints held next day, score, bias) and earnings
timing (flagged if inside ~21 days); both are logged with the setup and flow is a win-rate slice, so results can be split by flow agreement.

v38.1 — rotation STRAT lane for single stocks (the Vela-backtested leader rules): leader in a sector beating SPY, weekly candle green,
STRAT 2U-1 or failed 2D on the latest bar; buy-stop over the signal high for the next session only, stop at the signal low, 2R target,
half at +0.5R then break-even. Nightly stage "rotation strat" logs lane rotation_strat (graded next-bar-only, no failed-2U exit);
/api/rotation-strat; [digest rotation] lines. Order flow (footprint delta) stays a live check.

v38.0 — SPY/QQQ index pullback lane, the rules backtested in Vela 2018-2026 (trend setup, touch of SMA20 +/- 0.25 ATR within
10 days, a close in the top 40% of the bar beyond the zone within 3 bars, SPY on the right side of its 50-day; half at +0.5R then
break-even). SPY +9.6R / QQQ +4.5R; single stocks and XLP were about break-even, so the lane is index-only. Nightly stage
"index pullback" logs signals as lane index_pullback; the digest prints [digest index] (alert level, in the zone, signal, in a trade).

v37.15 — every filled setup is also graded with a "half at +0.5R, stop to break-even" exit on the same fill (before the partial:
the plan's stop and, for trigger plans, the failed-2U/2D close; after it: break-even, target or time). Shown in the Track record panel
and printed in the digest ([digest pbe]) next to the plan as-is, by lane and calls vs puts. Closed trades are regraded once by the nightly.

v37.12 — Focus filter on Tonight's plan (the default): pullbacks with the trend, failed-bounce puts and the latest session's Strong
post-earnings strangles; everything else stays under All.

v37.11 — reversal/counter-trend ideas hidden from Tonight's plan (still logged; a "show" link brings them back). Track record adds
the share of trades whose option reached +50%. Digest adds win-rate slices (lane, direction, group tag, market read, R/R and pairs).

v37.10 — strangle day 1 never moves forward to a heavier day 2 (KSS/ANF/DKS were re-logged 11/24); a ticker is logged at most once
per 7 days and the duplicates were removed.

v37.9 — MAX_CONTRACT (Render env) sets the max premium per contract for the nightly board, logging and digest; the page adopts it
(set to $200 on 11/24).

v37.8 — real breadth from the ~350-stock group universe (% above 20/50-day, 20-day highs vs lows), saved by the group-flow stage
and printed in the digest next to RSP/SPY, IWM/SPY, QQQ/SPY and credit.

v37.7 — plain-text digest written to the server log (board, open trades marked midday, closed trades, lane records, strangles):
after each nightly, at 12:30 ET on trading days, and on demand via GET /api/digest/print (public, returns no data, 5-min limit) or the
"Print digest" workflow. Lets the board be checked through the Render logs without opening the site.

v37.6 — strangle tracker confirms day 1 by the volume spike (calendar session or a neighbour, >= 1.5x the 20-day average);
calendars were a day off for PANW 11/18. Logs which reporters missed the day-1 check.

v37.5 — post-earnings strangle tracker: each night logs the strangle the screener would buy at the day-1 close for that session's
reporters and grades it on real option bars (leg +150%, -35% combined, time stop, exit-by); Track record panel by follow-through read
and odds. New day-1 follow-through read (close location, size vs usual reaction, with/against the market) on strangle plans and badges.

v37.4 — the nightly logs the board itself (wide scan, laggards, bases, earnings drift, put side) with the page's rules (shorts only when
the tape allows them); nights nobody opened the page (11/18, 11/19) and the put side were missing. 11/17 put-side setups back-filled.

v37.3 — a trigger plan is never "buy now" until price has crossed the trigger (a close a few cents short of it turned the Webull order
into an immediate buy limit, e.g. BSX/VST put-side setups 11/17). Entry-plan and put-side caches bumped.

v37.2 — put side: rotation-out leaders breaking down, catch-down laggards in falling groups, failed bounces into the falling 20-day
(/api/put-side, nightly stage "put side", shown when the market read allows shorts). Puts in an inflated market use a near-the-money
strike and a 10-session max hold. Track record splits calls vs puts per lane. Entry plans that fail to load retry and show a short message.

v36.7 — the watchdog thread was running in the gunicorn master (the module is loaded before the fork), invisible to the status page;
it now starts in the worker on the first request. KV reads expire after 30 s so status written by another process shows up.

v36.6 — nightly watchdog heartbeat: first check 90 s after boot, then every 5 min, logs each start/decision, and /api/nightly/status shows
its state (it failed to start the 11/16 run and left no trace).

v37.1 — catalysts: past-event recaps (takeaways, highlights, "at X investor day:") are dropped, undated items must read as a future
event ("to present", "will host", "upcoming"), numeric dates (11/4) are parsed, and a no-year date shortly before the article is
treated as already past. Cache key catalysts-v37:2.

v37.0 — post-earnings drift lane ("pead"): reporters 2–10 sessions after a ≥ 4% gap on ≥ 2× volume that closed strong and still hold
≥ 50% of the move; trigger = inside-bar break, else the post-earnings high; stop ≥ 1 ATR (≤ 2.5 ATR); target 2R. Contracts come from the
existing option_entry_plan (unchanged). Shows on Tonight's plan ("Earnings drift" filter) and the Earnings tab, logged and graded like
every lane. New Catalysts tab: 14-day earnings (Finnhub + Nasdaq, group universe + board), company events from Alpaca news headlines
(investor/analyst days, conference presentations, sales/deliveries, FDA, product events) and macro; catalyst line on plan cards.
Nightly stages: earnings drift, catalysts.

v36.5 — track record adds a "bought the dip instead" variant for trigger plans: a resting limit halfway to the stop (or the logged VP
level), stop/target/time exits, R in the original plan's units; shows fill rate and winners it would have missed. Back-filled.

v36.4 — free options-flow read on every plan name (end-of-day volume vs open interest, repeat days, held positions), feeds the
Flow factor; earnings inside the trade window get their own group; track record adds a day-1-grace variant and with/against-group tags
(group flow computed as of each log date, so past trades are tagged too). Nightly stages: group tags, options flow.

v36.3 — Tonight's plan and the Top Setups grid sort by trigger status: triggered / in zone first, then trigger set (closest first),
then waiting for a pullback, then not ready / not tradable. Section headers and "x% away" on each card.

v36.2 — fill-day stop-outs are checked against hourly bars: if the stock hit the stop before it traded through the trigger, the trade
isn't stopped (daily bars can't tell the order and the grader assumed the worst, e.g. CNC 11/13). Past fill-day stop-outs regraded once.

