import json
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
import yfinance as yf

from config import LOSS_REPORT_PATH
from journal import AdaptiveBrain, TradeJournal, ny_now_iso


class LossInvestigator:
    """
    Forensic analyzer for losing trades.
    Whenever a trade closes at a loss (e.g., hits -5% stop-loss), it investigates:
      1. Broad market drag (did SPY sell off during the hold?)
      2. Volatility / stop-hunt mismatch (was ATR% too high for a 5% stop, or did price rebound immediately?)
      3. Chased entry (was entry too extended above SMA20 or high RSI?)
      4. Weak relative strength / distribution volume before entry
      5. Overnight gap / news / earnings catalyst shock
    Then records a post-mortem report and updates AdaptiveBrain filters & weights for future picks.
    """

    def __init__(self, journal: TradeJournal, brain: AdaptiveBrain, report_path=LOSS_REPORT_PATH):
        self.journal = journal
        self.brain = brain
        self.report_path = report_path

    def _fetch_window_data(self, symbol: str, entry_date_str: str, exit_date_str: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        start_dt = datetime.strptime(entry_date_str[:10], "%Y-%m-%d") - timedelta(days=15)
        end_dt = datetime.strptime(exit_date_str[:10], "%Y-%m-%d") + timedelta(days=7)
        raw = yf.download(
            [symbol, "SPY"],
            start=start_dt.strftime("%Y-%m-%d"),
            end=end_dt.strftime("%Y-%m-%d"),
            interval="1d",
            auto_adjust=True,
            progress=False,
            group_by="ticker",
        )
        if raw.empty:
            return pd.DataFrame(), pd.DataFrame()
        sym_df = raw[symbol].dropna(how="all") if symbol in raw else pd.DataFrame()
        spy_df = raw["SPY"].dropna(how="all") if "SPY" in raw else pd.DataFrame()
        return sym_df, spy_df

    def _fetch_recent_headlines(self, symbol: str, limit: int = 3) -> list[str]:
        try:
            news = yf.Ticker(symbol).news or []
            headlines = []
            for item in news[:limit]:
                # yfinance >= 0.2.50 nests title under content.title or top-level title
                title = item.get("title") or (item.get("content") or {}).get("title")
                if title:
                    headlines.append(str(title))
            return headlines
        except Exception:
            return []

    def investigate_trade(
        self,
        trade: dict[str, Any],
        sym_df_override: pd.DataFrame | None = None,
        spy_df_override: pd.DataFrame | None = None,
        fetch_live_news: bool = True,
    ) -> dict[str, Any]:
        symbol = trade["symbol"]
        sector = trade.get("sector") or "Unknown"
        entry_price = float(trade["entry_price"])
        exit_price = float(trade["exit_price"] or entry_price * 0.95)
        pnl = float(trade["realized_pnl"] or 0.0)
        pct = float(trade["realized_pct"] or -5.0)
        entry_date = str(trade["trade_date"])[:10]
        exit_date = str(trade.get("exit_time") or entry_date)[:10]

        features: dict[str, Any] = {}
        if trade.get("entry_features_json"):
            try:
                features = json.loads(trade["entry_features_json"])
            except Exception:
                features = {}

        if sym_df_override is not None and spy_df_override is not None:
            sym_df, spy_df = sym_df_override, spy_df_override
        else:
            sym_df, spy_df = self._fetch_window_data(symbol, entry_date, exit_date)

        causes: list[str] = []
        findings: list[str] = []
        actions_taken: list[str] = []

        # --- Diagnostic 1: Broad Market Selloff (SPY correlation) ---
        spy_move_pct = 0.0
        if not spy_df.empty:
            hold_spy = spy_df.loc[(spy_df.index >= entry_date) & (spy_df.index <= exit_date)]
            if len(hold_spy) >= 1:
                spy_start = float(hold_spy["Open"].iloc[0])
                spy_end = float(hold_spy["Close"].iloc[-1])
                if spy_start > 0:
                    spy_move_pct = ((spy_end / spy_start) - 1.0) * 100.0

        if spy_move_pct <= -1.5:
            causes.append("MARKET_REGIME_DRAG")
            findings.append(f"Broad market sold off during hold (SPY {spy_move_pct:+.2f}%).")
            if not features.get("spy_above_sma20", True) and not self.brain.rules.get("require_spy_above_sma20"):
                self.brain.rules["require_spy_above_sma20"] = True
                msg = "Enabled `require_spy_above_sma20 = True` because entering while SPY < SMA20 led to market-drag stop-out."
                self.brain.record_lesson(msg)
                actions_taken.append(msg)
            else:
                old_v, new_v = self.brain.adjust_rule(
                    "min_rel_strength_20d",
                    +0.5,
                    f"{symbol} dragged down during SPY dip ({spy_move_pct:+.1f}%); demanding stronger relative strength.",
                )
                if new_v != old_v:
                    actions_taken.append(f"Raised `min_rel_strength_20d` {old_v}% -> {new_v}%.")

        # --- Diagnostic 2: Volatility Noise / Stop-Hunt Rebound ---
        atr_pct = float(features.get("atr_pct", 2.5))
        rebounded_after_stop = False
        worst_gap_pct = 0.0

        if not sym_df.empty:
            hold_sym = sym_df.loc[(sym_df.index >= entry_date) & (sym_df.index <= exit_date)]
            if len(hold_sym) >= 2:
                prev_closes = hold_sym["Close"].shift(1)
                gaps = ((hold_sym["Open"] / prev_closes) - 1.0) * 100.0
                worst_gap_pct = float(gaps.min()) if not gaps.dropna().empty else 0.0

            after_sym = sym_df.loc[sym_df.index > exit_date].head(3)
            if not after_sym.empty and float(after_sym["Close"].max()) >= entry_price * 1.01:
                rebounded_after_stop = True

        if atr_pct >= 3.0 or rebounded_after_stop:
            causes.append("HIGH_VOLATILITY_STOP_HUNT")
            detail = f"Entry ATR% was {atr_pct:.2f}% vs 5% stop"
            if rebounded_after_stop:
                detail += " and stock rebounded above entry within 3 days of stop-out (classic noise whip-saw)"
            findings.append(detail + ".")
            old_v, new_v = self.brain.adjust_rule(
                "max_atr_pct",
                -0.15,
                f"{symbol} whip-sawed -5% stop (ATR {atr_pct:.2f}%).",
            )
            self.brain.adjust_weight("volatility_fit", +2.0, f"Prioritize smoother ATR fit after {symbol} whip-saw")
            if new_v != old_v:
                actions_taken.append(f"Tightened `max_atr_pct` {old_v}% -> {new_v}% and boosted `volatility_fit` weight.")

        # --- Diagnostic 3: Chased Entry Price (Too Extended Above SMA20 / High RSI) ---
        dist_sma20 = float(features.get("dist_sma20_pct", 0.0))
        rsi_14 = float(features.get("rsi_14", 50.0))
        if dist_sma20 >= 2.2 or rsi_14 >= 56.0:
            causes.append("CHASED_EXTENDED_ENTRY")
            findings.append(
                f"Entry was somewhat extended ({dist_sma20:+.2f}% vs SMA20, RSI {rsi_14:.1f}), leaving less cushion before a normal mean-reversion pullback hit -5%."
            )
            old_d, new_d = self.brain.adjust_rule(
                "max_dist_above_sma20_pct",
                -0.25,
                f"Avoid chasing after {symbol} pulled back from +{dist_sma20:.1f}% above SMA20.",
            )
            old_r, new_r = self.brain.adjust_rule(
                "max_rsi",
                -1.0,
                f"Demand deeper RSI pullback after {symbol} loss (entry RSI {rsi_14:.1f}).",
            )
            self.brain.adjust_weight("pullback_value", +2.0, f"Demand better pullback pricing after {symbol} loss")
            actions_taken.append(
                f"Tightened entry ceiling (`max_dist_above_sma20_pct` -> {new_d}%, `max_rsi` -> {new_r}) to enforce cheaper pullback entries."
            )

        # --- Diagnostic 4: Weak Volume / Institutional Distribution ---
        vol_ratio = float(features.get("vol_ratio", 1.0))
        up_dn_vol = float(features.get("up_down_vol_ratio", 1.0))
        if vol_ratio < 0.95 or up_dn_vol < 0.95:
            causes.append("WEAK_VOLUME_OR_DISTRIBUTION")
            findings.append(
                f"Buyer conviction was light (entry vol ratio {vol_ratio:.2f}x, 15d up/down vol ratio {up_dn_vol:.2f}x)."
            )
            old_v, new_v = self.brain.adjust_rule(
                "min_volume_ratio",
                +0.05,
                f"Require stronger volume confirmation after {symbol} low-conviction fade.",
            )
            self.brain.adjust_weight("volume_quality", +1.5, f"Boost volume accumulation weight after {symbol} loss")
            if new_v != old_v:
                actions_taken.append(f"Increased `min_volume_ratio` {old_v}x -> {new_v}x.")

        # --- Diagnostic 5: Overnight Gap / Catalyst / News Shock ---
        headlines = self._fetch_recent_headlines(symbol) if fetch_live_news else []
        if worst_gap_pct <= -3.0:
            causes.append("OVERNIGHT_GAP_SHOCK")
            findings.append(f"Stock suffered an abrupt overnight gap down ({worst_gap_pct:+.2f}%), pointing to news/earnings shock.")
            old_e, new_e = self.brain.adjust_rule(
                "earnings_blackout_days",
                +1,
                f"Expanded pre-earnings blackout after {symbol} {worst_gap_pct:+.1f}% gap down.",
            )
            if new_e != old_e:
                actions_taken.append(f"Expanded `earnings_blackout_days` {old_e} -> {new_e} days.")

        if not causes:
            causes.append("NORMAL_TREND_FAILURE")
            findings.append("Setup met baseline trend/pullback criteria, but institutional follow-through failed.")
            self.brain.adjust_weight("trend_alignment", +1.5, f"Increase trend durability emphasis after {symbol} stop-out")
            actions_taken.append("Increased `trend_alignment` scoring weight.")

        # Always apply ticker cooldown & mild sector caution after a losing trade
        cd_expiry = self.brain.set_cooldown(symbol, from_date=exit_date)
        self.brain.add_sector_penalty(sector, points=3.0)
        actions_taken.append(f"Placed `{symbol}` on cooldown until {cd_expiry} and added +3.0 caution penalty to `{sector}` sector.")

        # Update brain counters & save
        self.brain.data["stats"]["total_investigations"] = int(self.brain.data["stats"].get("total_investigations", 0)) + 1
        self.brain.save()

        summary_line = f"Causes: {', '.join(causes)} | Actions: {' '.join(actions_taken)}"
        self.journal.mark_investigated(int(trade["id"]), summary_line)
        self._append_markdown_report(trade, causes, findings, headlines, actions_taken, pnl, pct, spy_move_pct)

        return {
            "trade_id": trade["id"],
            "symbol": symbol,
            "causes": causes,
            "findings": findings,
            "headlines": headlines,
            "actions_taken": actions_taken,
        }

    def _append_markdown_report(
        self,
        trade: dict[str, Any],
        causes: list[str],
        findings: list[str],
        headlines: list[str],
        actions_taken: list[str],
        pnl: float,
        pct: float,
        spy_move_pct: float,
    ) -> None:
        if not self.report_path.exists():
            self.report_path.write_text(
                "# Swing Trader — Loss Investigations & Learned Improvements\n\n",
                encoding="utf-8",
            )
        lines = [
            f"## Trade #{trade['id']} — `{trade['symbol']}` ({trade.get('sector', 'Unknown')})",
            f"- **Investigated At:** {ny_now_iso()}",
            f"- **Entry -> Exit:** ${trade['entry_price']:.2f} ({trade['trade_date']}) -> ${trade['exit_price']:.2f} ({str(trade.get('exit_time', ''))[:10]})",
            f"- **Result:** `${pnl:+.2f}` (`{pct:+.2f}%`) | **SPY During Hold:** `{spy_move_pct:+.2f}%`",
            f"- **Diagnosed Root Causes:** `{', '.join(causes)}`",
            "- **Forensic Findings:**",
        ]
        for f_item in findings:
            lines.append(f"  - {f_item}")
        if headlines:
            lines.append("- **Recent News Context:**")
            for h in headlines:
                lines.append(f"  - {h}")
        lines.append("- **Adaptive Improvements Applied for Next Picks:**")
        for a_item in actions_taken:
            lines.append(f"  - {a_item}")
        lines.append("\n---\n\n")

        with open(self.report_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def investigate_all_pending(self, fetch_live_news: bool = True) -> list[dict[str, Any]]:
        pending = self.journal.get_uninvestigated_losses()
        results = []
        for tr in pending:
            results.append(self.investigate_trade(tr, fetch_live_news=fetch_live_news))
        return results
