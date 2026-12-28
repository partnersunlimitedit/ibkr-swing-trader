# Swing Trader — Loss Investigations & Learned Improvements

## Trade #4 — `CSCO` (Technology)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $117.85 (2026-07-09) -> $111.96 (2026-07-15)
- **Result:** `$-94.24` (`-5.00%`) | **SPY During Hold:** `+1.00%`
- **Diagnosed Root Causes:** `HIGH_VOLATILITY_STOP_HUNT`
- **Forensic Findings:**
  - Entry ATR% was 3.26% vs 5% stop.
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened `max_atr_pct` 3.6% -> 3.45% and boosted `volatility_fit` weight.
  - Placed `CSCO` on cooldown until 2026-07-29 and added +3.0 caution penalty to `Technology` sector.

---

## Trade #2 — `GE` (Industrials)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $358.49 (2026-07-09) -> $340.57 (2026-07-16)
- **Result:** `$-89.60` (`-5.00%`) | **SPY During Hold:** `+0.45%`
- **Diagnosed Root Causes:** `CHASED_EXTENDED_ENTRY, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Entry was somewhat extended (+0.20% vs SMA20, RSI 56.2), leaving less cushion before a normal mean-reversion pullback hit -5%.
  - Buyer conviction was light (entry vol ratio 0.85x, 15d up/down vol ratio 1.31x).
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 3.25%, `max_rsi` -> 59.0) to enforce cheaper pullback entries.
  - Increased `min_volume_ratio` 0.85x -> 0.9x.
  - Placed `GE` on cooldown until 2026-07-30 and added +3.0 caution penalty to `Industrials` sector.

---

## Trade #5 — `MS` (Financials)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $219.73 (2026-07-10) -> $208.74 (2026-07-17)
- **Result:** `$-98.91` (`-5.00%`) | **SPY During Hold:** `-1.16%`
- **Diagnosed Root Causes:** `CHASED_EXTENDED_ENTRY, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Entry was somewhat extended (+1.66% vs SMA20, RSI 59.2), leaving less cushion before a normal mean-reversion pullback hit -5%.
  - Buyer conviction was light (entry vol ratio 0.86x, 15d up/down vol ratio 0.84x).
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 3.0%, `max_rsi` -> 58.0) to enforce cheaper pullback entries.
  - Increased `min_volume_ratio` 0.9x -> 0.95x.
  - Placed `MS` on cooldown until 2026-07-31 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #6 — `ABNB` (Consumer Discretionary)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $146.54 (2026-07-14) -> $137.58 (2026-07-23)
- **Result:** `$-116.48` (`-6.11%`) | **SPY During Hold:** `-1.70%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, HIGH_VOLATILITY_STOP_HUNT, CHASED_EXTENDED_ENTRY`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -1.70%).
  - Entry ATR% was 3.11% vs 5% stop.
  - Entry was somewhat extended (+1.51% vs SMA20, RSI 56.1), leaving less cushion before a normal mean-reversion pullback hit -5%.
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -2.0% -> -1.5%.
  - Tightened `max_atr_pct` 3.45% -> 3.3% and boosted `volatility_fit` weight.
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 2.75%, `max_rsi` -> 57.0) to enforce cheaper pullback entries.
  - Placed `ABNB` on cooldown until 2026-08-06 and added +3.0 caution penalty to `Consumer Discretionary` sector.

---

## Trade #3 — `GS` (Financials)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $1044.64 (2026-07-09) -> $992.41 (2026-07-29)
- **Result:** `$-52.23` (`-5.00%`) | **SPY During Hold:** `-2.39%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -2.39%).
  - Buyer conviction was light (entry vol ratio 0.80x, 15d up/down vol ratio 0.75x).
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -1.5% -> -1.0%.
  - Increased `min_volume_ratio` 0.95x -> 1.0x.
  - Placed `GS` on cooldown until 2026-08-12 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #10 — `UNH` (Healthcare)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $418.09 (2026-07-16) -> $397.19 (2026-08-05)
- **Result:** `$-83.60` (`-5.00%`) | **SPY During Hold:** `+2.26%`
- **Diagnosed Root Causes:** `CHASED_EXTENDED_ENTRY`
- **Forensic Findings:**
  - Entry was somewhat extended (+1.08% vs SMA20, RSI 56.6), leaving less cushion before a normal mean-reversion pullback hit -5%.
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 2.5%, `max_rsi` -> 56.0) to enforce cheaper pullback entries.
  - Placed `UNH` on cooldown until 2026-08-19 and added +3.0 caution penalty to `Healthcare` sector.

---

## Trade #14 — `HON` (Industrials)
- **Investigated At:** 2026-12-27T15:02:09-05:00
- **Entry -> Exit:** $231.57 (2026-07-22) -> $219.99 (2026-08-20)
- **Result:** `$-92.64` (`-5.00%`) | **SPY During Hold:** `+2.14%`
- **Diagnosed Root Causes:** `HIGH_VOLATILITY_STOP_HUNT`
- **Forensic Findings:**
  - Entry ATR% was 3.17% vs 5% stop.
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened `max_atr_pct` 3.416% -> 3.266% and boosted `volatility_fit` weight.
  - Placed `HON` on cooldown until 2026-09-03 and added +3.0 caution penalty to `Industrials` sector.

---

## Trade #17 — `MS` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $215.73 (2026-08-04) -> $204.94 (2026-09-14)
- **Result:** `$-97.11` (`-5.00%`) | **SPY During Hold:** `+0.03%`
- **Diagnosed Root Causes:** `HIGH_VOLATILITY_STOP_HUNT`
- **Forensic Findings:**
  - Entry ATR% was 3.12% vs 5% stop.
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened `max_atr_pct` 3.359% -> 3.209% and boosted `volatility_fit` weight.
  - Placed `MS` on cooldown until 2026-09-28 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #1 — `SBUX` (Consumer Discretionary)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $102.67 (2026-07-08) -> $97.54 (2026-09-15)
- **Result:** `$-97.47` (`-5.00%`) | **SPY During Hold:** `-0.43%`
- **Diagnosed Root Causes:** `CHASED_EXTENDED_ENTRY`
- **Forensic Findings:**
  - Entry was somewhat extended (+1.77% vs SMA20, RSI 56.0), leaving less cushion before a normal mean-reversion pullback hit -5%.
- **Adaptive Improvements Applied for Next Picks:**
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 2.805%, `max_rsi` -> 57.225) to enforce cheaper pullback entries.
  - Placed `SBUX` on cooldown until 2026-09-29 and added +3.0 caution penalty to `Consumer Discretionary` sector.

---

## Trade #22 — `BAC` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $61.60 (2026-08-24) -> $58.52 (2026-09-15)
- **Result:** `$-98.56` (`-5.00%`) | **SPY During Hold:** `-0.97%`
- **Diagnosed Root Causes:** `WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Buyer conviction was light (entry vol ratio 1.41x, 15d up/down vol ratio 0.90x).
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `min_volume_ratio` 0.917x -> 0.967x.
  - Placed `BAC` on cooldown until 2026-09-29 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #16 — `UNP` (Industrials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $289.41 (2026-07-31) -> $274.94 (2026-09-21)
- **Result:** `$-86.82` (`-5.00%`) | **SPY During Hold:** `+0.37%`
- **Diagnosed Root Causes:** `WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Buyer conviction was light (entry vol ratio 1.18x, 15d up/down vol ratio 0.94x).
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `min_volume_ratio` 0.967x -> 1.017x.
  - Placed `UNP` on cooldown until 2026-10-05 and added +3.0 caution penalty to `Industrials` sector.

---

## Trade #26 — `SCHW` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $107.41 (2026-09-15) -> $102.04 (2026-09-22)
- **Result:** `$-96.66` (`-5.00%`) | **SPY During Hold:** `+2.00%`
- **Diagnosed Root Causes:** `NORMAL_TREND_FAILURE`
- **Forensic Findings:**
  - Setup met baseline trend/pullback criteria, but institutional follow-through failed.
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `trend_alignment` scoring weight.
  - Placed `SCHW` on cooldown until 2026-10-06 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #28 — `AMZN` (Consumer Discretionary)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $258.45 (2026-09-21) -> $245.53 (2026-09-28)
- **Result:** `$-90.44` (`-5.00%`) | **SPY During Hold:** `-0.08%`
- **Diagnosed Root Causes:** `WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Buyer conviction was light (entry vol ratio 1.29x, 15d up/down vol ratio 0.90x).
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `min_volume_ratio` 1.017x -> 1.05x.
  - Placed `AMZN` on cooldown until 2026-10-12 and added +3.0 caution penalty to `Consumer Discretionary` sector.

---

## Trade #21 — `JPM` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $349.83 (2026-08-21) -> $332.34 (2026-09-29)
- **Result:** `$-87.45` (`-5.00%`) | **SPY During Hold:** `+0.01%`
- **Diagnosed Root Causes:** `WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Buyer conviction was light (entry vol ratio 1.54x, 15d up/down vol ratio 0.88x).
- **Adaptive Improvements Applied for Next Picks:**
  - Placed `JPM` on cooldown until 2026-10-13 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #31 — `DE` (Industrials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $667.26 (2026-10-01) -> $633.90 (2026-10-09)
- **Result:** `$-66.72` (`-5.00%`) | **SPY During Hold:** `+1.86%`
- **Diagnosed Root Causes:** `NORMAL_TREND_FAILURE`
- **Forensic Findings:**
  - Setup met baseline trend/pullback criteria, but institutional follow-through failed.
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `trend_alignment` scoring weight.
  - Placed `DE` on cooldown until 2026-10-23 and added +3.0 caution penalty to `Industrials` sector.

---

## Trade #33 — `NVDA` (Technology)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $228.16 (2026-10-13) -> $214.96 (2026-10-15)
- **Result:** `$-105.63` (`-5.79%`) | **SPY During Hold:** `-0.71%`
- **Diagnosed Root Causes:** `WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Buyer conviction was light (entry vol ratio 1.30x, 15d up/down vol ratio 0.94x).
- **Adaptive Improvements Applied for Next Picks:**
  - Increased `min_volume_ratio` 0.995x -> 1.045x.
  - Placed `NVDA` on cooldown until 2026-10-29 and added +3.0 caution penalty to `Technology` sector.

---

## Trade #38 — `TMO` (Healthcare)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $697.85 (2026-11-03) -> $662.96 (2026-11-06)
- **Result:** `$-69.78` (`-5.00%`) | **SPY During Hold:** `-2.32%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, CHASED_EXTENDED_ENTRY, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -2.32%).
  - Entry was somewhat extended (+2.42% vs SMA20, RSI 58.1), leaving less cushion before a normal mean-reversion pullback hit -5%.
  - Buyer conviction was light (entry vol ratio 0.85x, 15d up/down vol ratio 1.02x).
- **Adaptive Improvements Applied for Next Picks:**
  - Enabled `require_spy_above_sma20 = True` because entering while SPY < SMA20 led to market-drag stop-out.
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 3.06%, `max_rsi` -> 58.244) to enforce cheaper pullback entries.
  - Increased `min_volume_ratio` 0.924x -> 0.974x.
  - Placed `TMO` on cooldown until 2026-11-20 and added +3.0 caution penalty to `Healthcare` sector.

---

## Trade #32 — `MRK` (Healthcare)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $144.68 (2026-10-09) -> $137.45 (2026-11-18)
- **Result:** `$-93.99` (`-5.00%`) | **SPY During Hold:** `-5.93%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -5.93%).
  - Buyer conviction was light (entry vol ratio 1.84x, 15d up/down vol ratio 0.89x).
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -1.897% -> -1.397%.
  - Increased `min_volume_ratio` 0.955x -> 1.005x.
  - Placed `MRK` on cooldown until 2026-12-02 and added +3.0 caution penalty to `Healthcare` sector.

---

## Trade #37 — `UNH` (Healthcare)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $401.85 (2026-11-03) -> $381.76 (2026-11-18)
- **Result:** `$-80.36` (`-5.00%`) | **SPY During Hold:** `-2.99%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION, OVERNIGHT_GAP_SHOCK`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -2.99%).
  - Buyer conviction was light (entry vol ratio 0.80x, 15d up/down vol ratio 1.29x).
  - Stock suffered an abrupt overnight gap down (-3.10%), pointing to news/earnings shock.
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -1.397% -> -0.897%.
  - Increased `min_volume_ratio` 1.005x -> 1.05x.
  - Expanded `earnings_blackout_days` 7 -> 8 days.
  - Placed `UNH` on cooldown until 2026-12-02 and added +3.0 caution penalty to `Healthcare` sector.

---

## Trade #35 — `TXN` (Technology)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $283.27 (2026-10-21) -> $269.11 (2026-11-20)
- **Result:** `$-99.12` (`-5.00%`) | **SPY During Hold:** `-10.55%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, HIGH_VOLATILITY_STOP_HUNT, OVERNIGHT_GAP_SHOCK`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -10.55%).
  - Entry ATR% was 3.18% vs 5% stop.
  - Stock suffered an abrupt overnight gap down (-3.07%), pointing to news/earnings shock.
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -0.897% -> -0.397%.
  - Tightened `max_atr_pct` 3.51% -> 3.36% and boosted `volatility_fit` weight.
  - Expanded `earnings_blackout_days` 8 -> 9 days.
  - Placed `TXN` on cooldown until 2026-12-04 and added +3.0 caution penalty to `Technology` sector.

---

## Trade #24 — `MSFT` (Technology)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $491.49 (2026-09-10) -> $466.92 (2026-12-03)
- **Result:** `$-98.28` (`-5.00%`) | **SPY During Hold:** `-3.55%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -3.55%).
  - Buyer conviction was light (entry vol ratio 0.76x, 15d up/down vol ratio 1.17x).
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -0.637% -> -0.137%.
  - Increased `min_volume_ratio` 1.02x -> 1.05x.
  - Placed `MSFT` on cooldown until 2026-12-17 and added +3.0 caution penalty to `Technology` sector.

---

## Trade #39 — `UNP` (Industrials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $301.25 (2026-12-01) -> $286.19 (2026-12-10)
- **Result:** `$-90.36` (`-5.00%`) | **SPY During Hold:** `-4.35%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, CHASED_EXTENDED_ENTRY`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -4.35%).
  - Entry was somewhat extended (+1.50% vs SMA20, RSI 57.1), leaving less cushion before a normal mean-reversion pullback hit -5%.
- **Adaptive Improvements Applied for Next Picks:**
  - Raised `min_rel_strength_20d` -0.137% -> 0.0%.
  - Tightened entry ceiling (`max_dist_above_sma20_pct` -> 2.932%, `max_rsi` -> 57.731) to enforce cheaper pullback entries.
  - Placed `UNP` on cooldown until 2026-12-24 and added +3.0 caution penalty to `Industrials` sector.

---

## Trade #40 — `BLK` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $1160.56 (2026-12-01) -> $1102.53 (2026-12-10)
- **Result:** `$-58.03` (`-5.00%`) | **SPY During Hold:** `-4.35%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -4.35%).
  - Buyer conviction was light (entry vol ratio 1.19x, 15d up/down vol ratio 0.84x).
- **Adaptive Improvements Applied for Next Picks:**
  - Placed `BLK` on cooldown until 2026-12-24 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #45 — `PYPL` (Financials)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $57.89 (2026-12-03) -> $55.00 (2026-12-10)
- **Result:** `$-98.26` (`-4.99%`) | **SPY During Hold:** `-4.04%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -4.04%).
  - Buyer conviction was light (entry vol ratio 1.54x, 15d up/down vol ratio 0.81x).
- **Adaptive Improvements Applied for Next Picks:**
  - Placed `PYPL` on cooldown until 2026-12-24 and added +3.0 caution penalty to `Financials` sector.

---

## Trade #42 — `CVX` (Energy)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $215.67 (2026-12-02) -> $201.30 (2026-12-11)
- **Result:** `$-129.33` (`-6.66%`) | **SPY During Hold:** `-4.43%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, OVERNIGHT_GAP_SHOCK`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -4.43%).
  - Stock suffered an abrupt overnight gap down (-4.18%), pointing to news/earnings shock.
- **Adaptive Improvements Applied for Next Picks:**
  - Expanded `earnings_blackout_days` 9 -> 10 days.
  - Placed `CVX` on cooldown until 2026-12-25 and added +3.0 caution penalty to `Energy` sector.

---

## Trade #43 — `TMO` (Healthcare)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $702.01 (2026-12-02) -> $666.91 (2026-12-11)
- **Result:** `$-70.20` (`-5.00%`) | **SPY During Hold:** `-4.43%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -4.43%).
- **Adaptive Improvements Applied for Next Picks:**
  - Placed `TMO` on cooldown until 2026-12-25 and added +3.0 caution penalty to `Healthcare` sector.

---

## Trade #46 — `WMT` (Consumer Staples)
- **Investigated At:** 2026-12-27T15:02:10-05:00
- **Entry -> Exit:** $125.79 (2026-12-03) -> $119.06 (2026-12-16)
- **Result:** `$-100.95` (`-5.35%`) | **SPY During Hold:** `-5.04%`
- **Diagnosed Root Causes:** `MARKET_REGIME_DRAG, WEAK_VOLUME_OR_DISTRIBUTION`
- **Forensic Findings:**
  - Broad market sold off during hold (SPY -5.04%).
  - Buyer conviction was light (entry vol ratio 1.00x, 15d up/down vol ratio 0.88x).
- **Adaptive Improvements Applied for Next Picks:**
  - Placed `WMT` on cooldown until 2026-12-30 and added +3.0 caution penalty to `Consumer Staples` sector.

---

