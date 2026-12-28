import argparse
import asyncio
import json
from pathlib import Path

import pandas as pd

from config import (
    DATA_DIR,
    MAX_TRADES_PER_DAY,
    REPORTS_DIR,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    TRADE_SIZE_USD,
)
from ibkr_broker import IBKRSwingBroker
from investigator import LossInvestigator
from journal import AdaptiveBrain, TradeJournal, ny_today_str
from screener import SwingScreener


def print_brain_summary(brain: AdaptiveBrain) -> None:
    stats = brain.data["stats"]
    print("\n=== Adaptive Brain & Learned Rules ===")
    print(
        f"Closed Trades: {stats['total_closed']} (Wins: {stats['wins']} | Losses: {stats['losses']}) "
        f"| Loss Investigations Run: {stats['total_investigations']}"
    )
    r = brain.rules
    print(
        f"Active Entry Filters: ATR% [{r['min_atr_pct']}..{r['max_atr_pct']}%] | "
        f"RSI [{r['min_rsi']}..{r['max_rsi']}] | "
        f"Dist vs SMA20 [{r['min_dist_above_sma20_pct']}..+{r['max_dist_above_sma20_pct']}%] | "
        f"Min Vol Ratio {r['min_volume_ratio']}x | Earnings Blackout {r['earnings_blackout_days']}d | "
        f"SPY>SMA20 Required: {r['require_spy_above_sma20']}"
    )
    active_cds = {k: v for k, v in brain.data.get("cooldowns", {}).items() if v >= ny_today_str()}
    if active_cds:
        print(f"Active Ticker Cooldowns: {active_cds}")
    if brain.data.get("sector_penalties"):
        print(f"Sector Caution Penalties: {brain.data['sector_penalties']}")
    recent_lessons = brain.data.get("learning_history", [])[-3:]
    if recent_lessons:
        print("Recent Learned Adjustments:")
        for item in recent_lessons:
            print(f"  - [{item['timestamp'][:10]}] {item['lesson']}")


def print_candidates(picks, meta) -> None:
    regime = meta.get("regime", {})
    if regime:
        print(
            f"\nMarket Regime (SPY ${regime['spy_close']}): "
            f">SMA20={regime['spy_above_sma20']} | >SMA50={regime['spy_above_sma50']} | "
            f">SMA200={regime['spy_above_sma200']} | 20d Return={regime['spy_ret_20d_pct']:+.2f}%"
        )
    if meta.get("blocked_reason"):
        print(f"Market Guard Active: {meta['blocked_reason']}")
        return

    print(
        f"Screened Universe: {meta.get('qualified_count', 0)} setups passed filters -> "
        f"Top {len(picks)} selected (Cap: ${TRADE_SIZE_USD:,.0f}/trade, +15% TP, -5% SL, max {MAX_TRADES_PER_DAY}/day):"
    )
    if not picks:
        print("  No high-conviction setups met all entry & risk filters right now (capital preserved).")
        return

    for idx, c in enumerate(picks, 1):
        earn_str = (
            f"{c.features.get('days_until_earnings')}d"
            if c.features.get("days_until_earnings") is not None
            else "N/A"
        )
        print(
            f"\n  #{idx} {c.symbol} ({c.sector}) | Score: {c.score:.1f}/100 | Earnings: {earn_str}\n"
            f"     Order Plan : BUY {c.quantity} sh @ ~${c.suggested_entry:.2f} (${c.notional_usd:,.2f}) [DAY Limit, RTH]\n"
            f"     Stop-Win   : ${c.take_profit:.2f} (+15.0%) [GTC Limit, Extended-Hours ON]\n"
            f"     Stop-Loss  : ${c.stop_loss:.2f} (-5.0%)  [GTC Stop, Regular-Hours ONLY]\n"
            f"     Why Picked : {c.rationale}"
        )


async def cmd_status() -> None:
    journal = TradeJournal()
    brain = AdaptiveBrain()
    investigator = LossInvestigator(journal, brain)
    broker = IBKRSwingBroker(journal, brain)

    await broker.connect()
    try:
        closed = await broker.sync_trades_with_broker()
        if closed:
            print(f"Detected {len(closed)} newly closed trade(s) from IBKR.")
        reports = investigator.investigate_all_pending()
        for rep in reports:
            print(f"[LOSS INVESTIGATED] {rep['symbol']}: {rep['causes']} -> {rep['actions_taken']}")

        overview = await broker.get_account_overview()
        print("\n=== IBKR Paper Account Status ===")
        print(f"Account        : {overview.get('accounts')}")
        print(f"Net Liquidation: ${overview.get('NetLiquidation', 0):,.2f}")
        print(f"Total Cash     : ${overview.get('TotalCashValue', 0):,.2f}")
        print(f"Buying Power   : ${overview.get('BuyingPower', 0):,.2f}")
        print(f"Trades Today   : {journal.count_trades_on_date()} / {MAX_TRADES_PER_DAY}")
        print(f"Open Positions ({len(overview['positions'])}): {overview['positions']}")
        print(f"Working Orders ({len(overview['open_orders'])}): {len(overview['open_orders'])} order legs active")
        print_brain_summary(brain)
    finally:
        broker.disconnect()


async def cmd_scan(connect_ib: bool = True) -> None:
    journal = TradeJournal()
    brain = AdaptiveBrain()
    investigator = LossInvestigator(journal, brain)
    excluded = set(journal.get_active_symbols())

    if connect_ib:
        broker = IBKRSwingBroker(journal, brain)
        try:
            await broker.connect()
            await broker.sync_trades_with_broker()
            overview = await broker.get_account_overview()
            for p in overview["positions"]:
                excluded.add(p["symbol"])
            for o in overview["open_orders"]:
                excluded.add(o["symbol"])
        except Exception as e:
            print(f"(Note: Could not sync live IB Gateway during scan: {e})")
        finally:
            broker.disconnect()

    reports = investigator.investigate_all_pending()
    for rep in reports:
        print(f"\n[LEARNED FROM LOSS] {rep['symbol']} -> {', '.join(rep['causes'])}")
        for act in rep["actions_taken"]:
            print(f"  * {act}")

    print_brain_summary(brain)

    trades_today = journal.count_trades_on_date()
    remaining_slots = max(0, MAX_TRADES_PER_DAY - trades_today)
    print(f"\nDaily Trade Slots Used Today: {trades_today}/{MAX_TRADES_PER_DAY} (Remaining: {remaining_slots})")

    screener = SwingScreener(brain)
    picks, meta = screener.scan(excluded_symbols=excluded, max_picks=max(1, remaining_slots or 3))
    print_candidates(picks, meta)


async def cmd_trade(max_orders_override: int | None = None) -> None:
    journal = TradeJournal()
    brain = AdaptiveBrain()
    investigator = LossInvestigator(journal, brain)
    broker = IBKRSwingBroker(journal, brain)

    await broker.connect()
    try:
        # 1. Reconcile open trades & run post-loss investigation BEFORE selecting today's trades
        newly_closed = await broker.sync_trades_with_broker()
        if newly_closed:
            print(f"Synced {len(newly_closed)} newly closed trade(s).")
        reports = investigator.investigate_all_pending()
        for rep in reports:
            print(f"\n[LOSS POST-MORTEM & ADAPTATION] {rep['symbol']}: {', '.join(rep['causes'])}")
            for act in rep["actions_taken"]:
                print(f"  -> {act}")

        # 2. Enforce max 3 trades per day
        trades_today = journal.count_trades_on_date()
        remaining_slots = max(0, MAX_TRADES_PER_DAY - trades_today)
        if max_orders_override is not None:
            remaining_slots = min(remaining_slots, max_orders_override)

        if remaining_slots <= 0:
            print(f"Daily trade limit reached ({trades_today}/{MAX_TRADES_PER_DAY} trades today). Standing pat.")
            return

        overview = await broker.get_account_overview()
        excluded = set(journal.get_active_symbols())
        for p in overview["positions"]:
            excluded.add(p["symbol"])
        for o in overview["open_orders"]:
            excluded.add(o["symbol"])

        # 3. Screen for best entries using latest adaptive rules
        screener = SwingScreener(brain)
        picks, meta = screener.scan(excluded_symbols=excluded, max_picks=remaining_slots)
        print_candidates(picks, meta)

        if not picks:
            return

        # 4. Submit atomic $2,000 (+15% TP / -5% SL) GTC bracket orders
        print(f"\nSubmitting {len(picks)} bracket trade(s) to IB Gateway...")
        for cand in picks:
            res = await broker.place_bracket_swing_trade(cand)
            if res.get("placed"):
                print(
                    f"  [ORDER SUBMITTED] {res['symbol']}: BUY {res['quantity']} sh @ ${res['entry_price']:.2f} "
                    f"(${res['notional_usd']:,.2f}) | TP ${res['take_profit_price']:.2f} (+15%) | "
                    f"SL ${res['stop_loss_price']:.2f} (-5%) | IB Status: {res['ib_status']} "
                    f"(Order IDs: {res['parent_order_id']}/{res['tp_order_id']}/{res['sl_order_id']})"
                )
            else:
                print(f"  [ORDER SKIPPED/REJECTED] {cand.symbol}: {res.get('reason')}")
    finally:
        broker.disconnect()


def cmd_backtest_learn(sim_days: int = 120, apply_lessons: bool = False) -> None:
    """
    Walk-forward historical simulation of the exact $2,000 | +15% TP | -5% SL | max 3/day system,
    including live loss investigation & rule adaptation after every losing trade!
    """
    sim_db = DATA_DIR / "sim_backtest.db"
    sim_brain_path = DATA_DIR / "sim_brain.json"
    sim_report_path = REPORTS_DIR / "backtest_loss_investigations.md"
    for p in (sim_db, sim_brain_path, sim_report_path):
        if p.exists():
            p.unlink()

    journal = TradeJournal(db_path=sim_db)
    brain = AdaptiveBrain(path=sim_brain_path)
    investigator = LossInvestigator(journal, brain, report_path=sim_report_path)
    screener = SwingScreener(brain)

    print(f"Downloading 2-year daily history for {len(screener.universe)} US stocks + SPY...")
    full_data = screener.fetch_history(period="2y")
    if "SPY" not in full_data:
        print("Failed to load SPY data for backtest.")
        return

    spy_dates = full_data["SPY"].index
    test_dates = spy_dates[-sim_days:]
    print(
        f"Running walk-forward adaptive backtest over {len(test_dates)} trading days "
        f"({str(test_dates[0])[:10]} -> {str(test_dates[-1])[:10]})..."
    )

    open_sim_trades: list[dict] = []

    for current_ts in test_dates:
        d_str = current_ts.strftime("%Y-%m-%d")

        # 1. Check exits (+15% TP or -5% SL) on existing open trades first
        still_open = []
        for tr in open_sim_trades:
            sym = tr["symbol"]
            df = full_data[sym]
            if current_ts not in df.index:
                still_open.append(tr)
                continue
            bar = df.loc[current_ts]
            lo = float(bar["Low"])
            hi = float(bar["High"])
            op = float(bar["Open"])

            # Conservative fill order: check gap/stop-loss first if both hit same day
            if lo <= tr["stop_loss_price"]:
                exit_px = min(op, tr["stop_loss_price"]) if op < tr["stop_loss_price"] else tr["stop_loss_price"]
                closed = journal.close_trade(tr["id"], exit_px, "Stop-Loss (-5%) hit", exit_time=d_str)
                brain.data["stats"]["total_closed"] += 1
                brain.data["stats"]["losses"] += 1
                # Slice data around the trade + 3 days post-exit only up to current_ts (no lookahead!)
                sym_slice = df.loc[:current_ts].tail(30)
                spy_slice = full_data["SPY"].loc[:current_ts].tail(30)
                investigator.investigate_trade(
                    closed,
                    sym_df_override=sym_slice,
                    spy_df_override=spy_slice,
                    fetch_live_news=False,
                )
            elif hi >= tr["take_profit_price"]:
                exit_px = max(op, tr["take_profit_price"]) if op > tr["take_profit_price"] else tr["take_profit_price"]
                journal.close_trade(tr["id"], exit_px, "Take-Profit (+15%) hit", exit_time=d_str)
                brain.data["stats"]["total_closed"] += 1
                brain.data["stats"]["wins"] += 1
                brain.decay_sector_penalties()
                brain.save()
            else:
                still_open.append(tr)

        open_sim_trades = still_open
        if len(open_sim_trades) >= 12:
            continue

        # 2. Slice historical data strictly up to current_ts (zero look-ahead bias)
        sliced = {sym: df.loc[:current_ts] for sym, df in full_data.items() if current_ts in df.index and len(df.loc[:current_ts]) >= 205}
        if "SPY" not in sliced:
            continue

        active_syms = {t["symbol"] for t in open_sim_trades}
        slots = min(MAX_TRADES_PER_DAY, 12 - len(open_sim_trades))
        picks, _ = screener.scan(
            excluded_symbols=active_syms,
            max_picks=slots,
            check_earnings=False,
            history_override=sliced,
            as_of_date=d_str,
        )

        for cand in picks:
            tid = journal.record_entry(
                symbol=cand.symbol,
                quantity=cand.quantity,
                entry_price=cand.suggested_entry,
                take_profit_price=cand.take_profit,
                stop_loss_price=cand.stop_loss,
                parent_order_id=None,
                tp_order_id=None,
                sl_order_id=None,
                entry_score=cand.score,
                sector=cand.sector,
                entry_features=cand.features,
                trade_date=d_str,
                status="OPEN",
            )
            open_sim_trades.append(
                {
                    "id": tid,
                    "symbol": cand.symbol,
                    "entry_price": cand.suggested_entry,
                    "take_profit_price": cand.take_profit,
                    "stop_loss_price": cand.stop_loss,
                }
            )

    # Summarize closed + mark-to-market open trades
    with journal._conn() as conn:
        closed_rows = [dict(r) for r in conn.execute("SELECT * FROM trades WHERE status LIKE 'CLOSED_%'").fetchall()]

    total_realized = sum(float(r["realized_pnl"] or 0.0) for r in closed_rows)
    wins = [r for r in closed_rows if r["status"] == "CLOSED_WIN"]
    losses = [r for r in closed_rows if r["status"] == "CLOSED_LOSS"]

    unrealized = 0.0
    for tr in open_sim_trades:
        last_px = float(full_data[tr["symbol"]]["Close"].loc[test_dates[-1]])
        qty = int(TRADE_SIZE_USD // tr["entry_price"])
        unrealized += (last_px - tr["entry_price"]) * qty

    win_rate = (len(wins) / len(closed_rows) * 100.0) if closed_rows else 0.0
    # Note: With +15% win / -5% loss (3:1 R:R), breakeven win rate is only 25.0%!
    print("\n=== Walk-Forward Adaptive Backtest Results ===")
    print(f"Closed Trades    : {len(closed_rows)} (Wins: {len(wins)} | Losses: {len(losses)})")
    print(f"Win Rate         : {win_rate:.1f}% (Breakeven needed at +15%/-5% is only 25.0%)")
    print(f"Realized PnL     : ${total_realized:+,.2f} (on $2,000 fixed trade size)")
    print(f"Open Trades ({len(open_sim_trades):2d}) : ${unrealized:+,.2f} unrealized PnL")
    print(f"Combined Net PnL : ${(total_realized + unrealized):+,.2f}")
    print_brain_summary(brain)

    if apply_lessons:
        live_brain = AdaptiveBrain()
        live_brain.data["rules"] = brain.data["rules"]
        live_brain.data["weights"] = brain.data["weights"]
        live_brain.data["cooldowns"] = {
            k: v for k, v in brain.data.get("cooldowns", {}).items() if v >= ny_today_str()
        }
        live_brain.data["sector_penalties"] = brain.data.get("sector_penalties", {})
        live_brain.data["learning_history"] = [
            {"timestamp": ny_today_str(), "lesson": f"Pre-trained adaptive rules from {sim_days}-day walk-forward simulation."}
        ]
        live_brain.save()
        print("\nApplied pre-trained adaptive filters, weights & active cooldowns to live `adaptive_brain.json`!")


def main() -> None:
    parser = argparse.ArgumentParser(description="IBKR Auto Swing Trader ($2,000 | +15% TP | -5% SL | Self-Learning)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Check IBKR account, positions, daily trade slots, and learned rules")

    p_scan = sub.add_parser("scan", help="Dry-run: investigate any losses and show today's top <=3 picks")
    p_scan.add_argument("--offline", action="store_true", help="Skip IB Gateway connection during scan")

    p_trade = sub.add_parser("trade", help="Sync IBKR, learn from losses, and submit up to 3 $2,000 bracket trades")
    p_trade.add_argument("--max-orders", type=int, default=None, help="Optional cap below 3 for testing (e.g. 1)")

    p_bt = sub.add_parser("backtest", help="Run walk-forward historical test with loss-learning loop")
    p_bt.add_argument("--days", type=int, default=120, help="Trading days to simulate (default 120)")
    p_bt.add_argument("--apply-lessons", action="store_true", help="Copy learned rule thresholds to live brain")

    args = parser.parse_args()
    if args.cmd == "status":
        asyncio.run(cmd_status())
    elif args.cmd == "scan":
        asyncio.run(cmd_scan(connect_ib=not args.offline))
    elif args.cmd == "trade":
        asyncio.run(cmd_trade(max_orders_override=args.max_orders))
    elif args.cmd == "backtest":
        cmd_backtest_learn(sim_days=args.days, apply_lessons=args.apply_lessons)


if __name__ == "__main__":
    main()
