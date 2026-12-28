# IBKR Auto Swing Trader (`$2,000` | `+15%` Stop-Win | `-5%` Stop-Loss | Self-Learning)

Automated US Stock swing trading bot connected to **Interactive Brokers (IB Gateway)** on `127.0.0.1:4002`.

## Core Trading Rules
- **Trade Size:** Fixed **USD $2,000** maximum notional per trade (`floor(2000 / entry_price)` whole shares).
- **Entry Execution:** Regular Trading Hours (`outsideRth=False`) across the **3 peak US session windows** (`10:30 AM`, `1:30 PM`, and `3:30 PM ET` = `11:30 PM`, `2:30 AM`, and `4:30 AM HKT`).
- **Stop-Win (Take Profit):** **+15.0%** (`GTC` Limit Sell child order with **Extended-Hours `outsideRth=True`**, so Pre-Market / After-Hours spikes cash in profits immediately).
- **Stop-Lose (Stop Loss):** **-5.0%** (`GTC` Stop Sell child order restricted to **Regular Hours `outsideRth=False`**, protecting against thin-book overnight fake wicks) — **3:1 Reward-to-Risk**.
- **Daily Trade Cap:** Maximum **3 new trades per trading day** total across all 3 intraday checks, tracked persistently in SQLite (`data/trading_journal.db`).
- **Closed-Loop Loss Investigation & Self-Improvement:**
  - Before every scan or trade run, the bot reconciles all active orders/positions with IB Gateway.
  - If any trade closed at a loss, `investigator.py` performs a forensic post-mortem checking:
    1. **Market Regime Drag** (did `SPY` sell off during the hold?)
    2. **Volatility Whip-Saw** (was `ATR%` too noisy for a `-5%` stop, or did price rebound right after stopping out?)
    3. **Chased Extended Entry** (was entry too far above `20d SMA` or `RSI` too high?)
    4. **Weak Volume / Distribution** (did entry lack institutional accumulation?)
    5. **Overnight Gap / Catalyst Shock** (did an earnings/news gap hit?)
  - Writes a permanent post-mortem to `reports/loss_investigations.md` and updates `data/adaptive_brain.json` (tightening entry filters, adjusting factor weights, placing a 14-day cooldown on the losing stock, and applying temporary sector caution).

## Commands

Activate or invoke using `.venv/bin/python`:

```bash
cd /Users/rexlai/.gemini/antigravity/scratch/ibkr-swing-trader

# 1. Check IBKR account balance, positions, daily trade slots, and learned rules
.venv/bin/python -u bot.py status

# 2. Dry-run scan: syncs & investigates any closed losses, then previews today's top <=3 picks
.venv/bin/python -u bot.py scan

# 3. Execute paper/live trades: submits up to 3 atomic $2,000 (+15% TP / -5% SL) GTC bracket orders
.venv/bin/python -u bot.py trade

# Optional: test placing just 1 paper bracket order
.venv/bin/python -u bot.py trade --max-orders 1

# 4. Walk-forward 120-day historical backtest with live loss-learning loop
.venv/bin/python -u bot.py backtest --days 120
```

## Important IB Gateway Setting for Order Placement
To allow `bot.py trade` to submit paper bracket orders (not just read account data), make sure in **IB Gateway**:
`Configure` -> `Settings` -> `API` -> `Settings` -> **Uncheck `Read-Only API`** -> Click **Apply / OK**.
