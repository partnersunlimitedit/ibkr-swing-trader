from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from config import (
    DEFAULT_UNIVERSE,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    TRADE_SIZE_USD,
)
from journal import AdaptiveBrain, ny_today_str

# Sector lookup cache so we don't hammer Yahoo info endpoints unnecessarily
SECTOR_MAP = {
    "AAPL": "Technology", "MSFT": "Technology", "NVDA": "Technology", "AMD": "Technology",
    "AVGO": "Technology", "ORCL": "Technology", "CRM": "Technology", "ADBE": "Technology",
    "QCOM": "Technology", "AMAT": "Technology", "MU": "Technology", "PANW": "Technology",
    "CRWD": "Technology", "ANET": "Technology", "INTU": "Technology", "TXN": "Technology",
    "NOW": "Technology", "IBM": "Technology", "CSCO": "Technology", "PLTR": "Technology",
    "GOOGL": "Communication", "META": "Communication", "NFLX": "Communication",
    "DIS": "Communication", "TMUS": "Communication",
    "AMZN": "Consumer Discretionary", "UBER": "Industrials", "ABNB": "Consumer Discretionary",
    "COST": "Consumer Staples", "WMT": "Consumer Staples", "HD": "Consumer Discretionary",
    "LOW": "Consumer Discretionary", "TJX": "Consumer Discretionary", "NKE": "Consumer Discretionary",
    "SBUX": "Consumer Discretionary", "MCD": "Consumer Discretionary", "CMG": "Consumer Discretionary",
    "LULU": "Consumer Discretionary",
    "JPM": "Financials", "BAC": "Financials", "GS": "Financials", "MS": "Financials",
    "V": "Financials", "MA": "Financials", "AXP": "Financials", "BLK": "Financials",
    "SCHW": "Financials", "PYPL": "Financials",
    "LLY": "Healthcare", "UNH": "Healthcare", "JNJ": "Healthcare", "ABBV": "Healthcare",
    "MRK": "Healthcare", "TMO": "Healthcare", "ISRG": "Healthcare", "AMGN": "Healthcare",
    "GILD": "Healthcare", "VRTX": "Healthcare",
    "CAT": "Industrials", "DE": "Industrials", "GE": "Industrials", "HON": "Industrials",
    "UNP": "Industrials", "RTX": "Industrials", "LMT": "Industrials", "ETN": "Industrials",
    "XOM": "Energy", "CVX": "Energy", "COP": "Energy",
}


@dataclass
class TradeCandidate:
    symbol: str
    sector: str
    score: float
    last_close: float
    suggested_entry: float
    take_profit: float
    stop_loss: float
    quantity: int
    notional_usd: float
    rationale: str
    features: dict[str, Any]


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def days_until_earnings(symbol: str, ref_date: datetime | None = None) -> int | None:
    """Returns days until next upcoming earnings date, or None if unavailable."""
    try:
        tk = yf.Ticker(symbol)
        cal = tk.calendar
        if not cal:
            return None
        edates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if not edates:
            return None
        now_d = (ref_date or datetime.now()).date()
        upcoming = []
        for d in edates:
            d_obj = d.date() if hasattr(d, "date") else d
            delta = (d_obj - now_d).days
            if delta >= -1:
                upcoming.append(delta)
        return min(upcoming) if upcoming else None
    except Exception:
        return None


class SwingScreener:
    """
    Finds high-probability swing entries tailored specifically for a +15% TP / -5% SL (3:1 R:R) setup.
    Uses AdaptiveBrain parameters so every loss investigation refines future selections.
    """

    def __init__(self, brain: AdaptiveBrain, universe: list[str] | None = None):
        self.brain = brain
        self.universe = universe or DEFAULT_UNIVERSE

    def fetch_history(self, period: str = "1y") -> dict[str, pd.DataFrame]:
        tickers = sorted(set(self.universe + ["SPY"]))
        raw = yf.download(
            tickers,
            period=period,
            interval="1d",
            auto_adjust=True,
            progress=False,
            group_by="ticker",
            threads=True,
        )
        result: dict[str, pd.DataFrame] = {}
        if raw.empty:
            return result
        for sym in tickers:
            try:
                df = raw[sym].dropna(how="all").copy()
                if len(df) >= 205:
                    result[sym] = df
            except Exception:
                continue
        return result

    def evaluate_market_regime(self, spy_df: pd.DataFrame) -> dict[str, Any]:
        close = spy_df["Close"]
        vol = spy_df["Volume"]
        sma20 = float(close.rolling(20).mean().iloc[-1])
        sma50 = float(close.rolling(50).mean().iloc[-1])
        sma200 = float(close.rolling(200).mean().iloc[-1])
        last = float(close.iloc[-1])
        ret_20d = float(((last / close.iloc[-21]) - 1.0) * 100.0)
        ret_60d = float(((last / close.iloc[-61]) - 1.0) * 100.0)
        spy_vol_avg20 = float(vol.rolling(20).mean().iloc[-1])
        spy_vol_ratio = float(vol.iloc[-1] / spy_vol_avg20) if spy_vol_avg20 > 0 else 1.0
        return {
            "spy_close": round(last, 2),
            "spy_above_sma20": last >= sma20,
            "spy_above_sma50": last >= sma50,
            "spy_above_sma200": last >= sma200,
            "spy_ret_20d_pct": round(ret_20d, 2),
            "spy_ret_60d_pct": round(ret_60d, 2),
            "spy_vol_ratio": round(spy_vol_ratio, 2),
        }

    def scan(
        self,
        excluded_symbols: set[str] | None = None,
        max_picks: int = 3,
        check_earnings: bool = True,
        history_override: dict[str, pd.DataFrame] | None = None,
        as_of_date: str | None = None,
    ) -> tuple[list[TradeCandidate], dict[str, Any]]:
        excluded = excluded_symbols or set()
        rules = self.brain.rules
        weights = self.brain.weights
        sector_penalties = self.brain.data.get("sector_penalties", {})

        data = history_override or self.fetch_history(period="1y")
        if "SPY" not in data:
            return [], {"error": "Could not load SPY market benchmark data"}

        regime = self.evaluate_market_regime(data["SPY"])
        if rules.get("require_spy_above_sma50", True) and not regime["spy_above_sma50"]:
            # Still allow defensive relative-strength leaders only if SPY > SMA200, otherwise stand aside
            if not regime["spy_above_sma200"]:
                return [], {
                    "regime": regime,
                    "blocked_reason": "Broad market bear regime (SPY below SMA50 and SMA200) — protecting capital.",
                }
        if rules.get("require_spy_above_sma20", False) and not regime["spy_above_sma20"]:
            return [], {
                "regime": regime,
                "blocked_reason": "Adaptive rule `require_spy_above_sma20` active after market-drag loss; waiting for SPY > SMA20.",
            }

        prelim_candidates: list[TradeCandidate] = []

        for sym in self.universe:
            if sym in excluded or sym not in data:
                continue

            on_cd, cd_until = self.brain.is_on_cooldown(sym, as_of_date=as_of_date)
            if on_cd:
                continue

            df = data[sym]
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            open_p = df["Open"]
            vol = df["Volume"]

            last_close = float(close.iloc[-1])
            # Must afford at least 1 whole share within $2,000 cap
            if last_close > TRADE_SIZE_USD or last_close < 10.0:
                continue

            sma20_s = close.rolling(20).mean()
            sma50_s = close.rolling(50).mean()
            sma200_s = close.rolling(200).mean()
            sma20 = float(sma20_s.iloc[-1])
            sma50 = float(sma50_s.iloc[-1])
            sma200 = float(sma200_s.iloc[-1])
            sma50_prev = float(sma50_s.iloc[-10])

            # 1. Core Uptrend Filter: Close > SMA50 > SMA200 and rising 50d trend
            if not (last_close > sma50 and sma50 > sma200 and sma50 >= sma50_prev * 0.998):
                continue

            # 2. Volatility Filter tailored to -5% stop-loss / +15% take-profit
            atr = float(compute_atr(df, 14).iloc[-1])
            atr_pct = (atr / last_close) * 100.0
            if atr_pct > float(rules["max_atr_pct"]) or atr_pct < float(rules["min_atr_pct"]):
                continue

            # 3. Pullback & Momentum Turn Filter ("Good Entry Price" — don't chase overbought spikes)
            rsi_s = compute_rsi(close, 14)
            rsi = float(rsi_s.iloc[-1])
            rsi_prev = float(rsi_s.iloc[-2])
            if not (float(rules["min_rsi"]) <= rsi <= float(rules["max_rsi"])):
                continue

            dist_sma20_pct = ((last_close / sma20) - 1.0) * 100.0
            if not (
                float(rules["min_dist_above_sma20_pct"])
                <= dist_sma20_pct
                <= float(rules["max_dist_above_sma20_pct"])
            ):
                continue

            # Require signs of buyer support bounce (bullish close or RSI turning up)
            day_range = max(0.01, float(high.iloc[-1] - low.iloc[-1]))
            close_pos_in_range = float((last_close - low.iloc[-1]) / day_range)
            bullish_turn = (rsi > rsi_prev) or (last_close > float(open_p.iloc[-1]) and close_pos_in_range >= 0.55)
            if not bullish_turn:
                continue

            # 4. Volume & Distribution Check (pace-normalized against SPY volume so 10:30 AM intraday & half-day scans compare fairly)
            vol_avg20 = float(vol.rolling(20).mean().iloc[-1])
            raw_vol_ratio = float(vol.iloc[-1] / vol_avg20) if vol_avg20 > 0 else 1.0
            mkt_vol_scale = min(1.0, max(0.10, float(regime.get("spy_vol_ratio", 1.0))))
            vol_ratio = raw_vol_ratio / mkt_vol_scale
            if vol_ratio < float(rules["min_volume_ratio"]) * 0.8:
                continue

            # Compare average volume on up-days vs down-days over last 15 bars
            recent = df.iloc[-15:]
            up_vol = recent.loc[recent["Close"] >= recent["Open"], "Volume"].mean()
            dn_vol = recent.loc[recent["Close"] < recent["Open"], "Volume"].mean()
            up_down_vol_ratio = float(up_vol / dn_vol) if (pd.notna(dn_vol) and dn_vol > 0) else 1.1
            if pd.isna(up_down_vol_ratio):
                up_down_vol_ratio = 1.0

            # 5. 60-Day Primary Trend Relative Strength vs SPY (allows short-term 10-20d pullback without penalizing leadership)
            stock_ret_60d = float(((last_close / close.iloc[-61]) - 1.0) * 100.0)
            rel_strength_20d = stock_ret_60d - regime["spy_ret_60d_pct"]
            if rel_strength_20d < float(rules["min_rel_strength_20d"]):
                continue

            # Distance below 52-week high (check upside room / overhead resistance)
            high_52w = float(high.iloc[-252:].max())
            pct_from_52w_high = ((last_close / high_52w) - 1.0) * 100.0

            # --- Multi-Factor Entry Quality Score (0 - 100) ---
            # A) Pullback Value (highest score when hugging SMA20 within -1% to +1.5% and RSI ~ 45-52)
            ideal_dist = abs(dist_sma20_pct - 0.4)
            pullback_norm = max(0.0, 1.0 - (ideal_dist / 4.0)) * 0.65 + max(0.0, 1.0 - abs(rsi - 48.0) / 18.0) * 0.35

            # B) Trend Alignment (clear stack SMA20 >= SMA50 > SMA200 + proximity to 52w uptrend)
            trend_norm = (
                (0.5 if sma20 >= sma50 else 0.25)
                + min(0.5, max(0.0, (0.5 + pct_from_52w_high / 40.0)))
            )

            # C) Volatility Fit for 5% SL / 15% TP (sweet spot ATR% ~ 2.0% - 2.6%)
            vol_fit_norm = max(0.0, 1.0 - abs(atr_pct - 2.2) / 1.8)

            # D) Volume & Accumulation Quality
            vol_qual_norm = min(1.0, (min(vol_ratio, 1.6) / 1.6) * 0.5 + (min(up_down_vol_ratio, 1.5) / 1.5) * 0.5)

            # E) Relative Strength vs SPY
            rs_norm = min(1.0, max(0.0, (rel_strength_20d + 3.0) / 12.0))

            sector = SECTOR_MAP.get(sym, "Unknown")
            sec_penalty = float(sector_penalties.get(sector, 0.0))

            raw_score = (
                pullback_norm * weights["pullback_value"]
                + trend_norm * weights["trend_alignment"]
                + vol_fit_norm * weights["volatility_fit"]
                + vol_qual_norm * weights["volume_quality"]
                + rs_norm * weights["relative_strength"]
                - sec_penalty
            )

            # Suggested limit entry: slight tight limit at last close (updated with live quote at execution)
            entry_price = round(last_close, 2)
            qty = int(TRADE_SIZE_USD // entry_price)
            if qty < 1:
                continue

            tp_price = round(entry_price * (1.0 + TAKE_PROFIT_PCT), 2)
            sl_price = round(entry_price * (1.0 - STOP_LOSS_PCT), 2)
            notional = round(qty * entry_price, 2)

            features = {
                "rsi_14": round(rsi, 2),
                "atr_pct": round(atr_pct, 2),
                "dist_sma20_pct": round(dist_sma20_pct, 2),
                "dist_sma50_pct": round(((last_close / sma50) - 1.0) * 100.0, 2),
                "vol_ratio": round(vol_ratio, 2),
                "up_down_vol_ratio": round(up_down_vol_ratio, 2),
                "rel_strength_20d_pct": round(rel_strength_20d, 2),
                "pct_from_52w_high": round(pct_from_52w_high, 2),
                "close_pos_in_range": round(close_pos_in_range, 2),
                "spy_above_sma20": regime["spy_above_sma20"],
                "spy_above_sma50": regime["spy_above_sma50"],
            }

            rationale = (
                f"Uptrend pullback near 20d SMA ({dist_sma20_pct:+.1f}%), RSI {rsi:.1f} turning up, "
                f"ATR {atr_pct:.2f}% fits -5% stop, 60d RS vs SPY {rel_strength_20d:+.1f}%."
            )

            prelim_candidates.append(
                TradeCandidate(
                    symbol=sym,
                    sector=sector,
                    score=round(raw_score, 2),
                    last_close=last_close,
                    suggested_entry=entry_price,
                    take_profit=tp_price,
                    stop_loss=sl_price,
                    quantity=qty,
                    notional_usd=notional,
                    rationale=rationale,
                    features=features,
                )
            )

        # Sort highest score first
        prelim_candidates.sort(key=lambda c: c.score, reverse=True)

        # Final pass: check upcoming earnings blackout on top contenders & cap sector concentration (max 2 per sector/day)
        final_picks: list[TradeCandidate] = []
        sector_counts: dict[str, int] = {}
        blackout_days = int(rules.get("earnings_blackout_days", 7))

        for cand in prelim_candidates[: max_picks * 3]:
            if len(final_picks) >= max_picks:
                break
            if sector_counts.get(cand.sector, 0) >= 2:
                continue
            if check_earnings:
                d_earn = days_until_earnings(cand.symbol)
                cand.features["days_until_earnings"] = d_earn
                if d_earn is not None and 0 <= d_earn <= blackout_days:
                    continue
            sector_counts[cand.sector] = sector_counts.get(cand.sector, 0) + 1
            final_picks.append(cand)

        meta = {
            "regime": regime,
            "qualified_count": len(prelim_candidates),
            "selected_count": len(final_picks),
        }
        return final_picks, meta
