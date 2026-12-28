import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from config import BRAIN_PATH, DB_PATH

NY_TZ = ZoneInfo("America/New_York")


def ny_today_str() -> str:
    return datetime.now(NY_TZ).strftime("%Y-%m-%d")


def ny_now_iso() -> str:
    return datetime.now(NY_TZ).isoformat(timespec="seconds")


DEFAULT_ADAPTIVE_BRAIN: dict[str, Any] = {
    "version": 1,
    "updated_at": None,
    "stats": {
        "total_closed": 0,
        "wins": 0,
        "losses": 0,
        "total_investigations": 0,
    },
    # Tunable screening parameters learned & refined from past losses
    "rules": {
        "max_atr_pct": 3.6,                 # Avoid noisy stocks that randomly hit -5% stop
        "min_atr_pct": 1.1,                 # Must move enough to reach +15% in swing horizon
        "min_rsi": 36.0,                    # Pullback zone lower bound
        "max_rsi": 60.0,                    # Avoid overbought chasing
        "max_dist_above_sma20_pct": 3.5,    # Max % above 20d SMA ("good entry price" discipline)
        "min_dist_above_sma20_pct": -3.0,   # Allow shallow dip just below SMA20 if SMA50 holds
        "min_volume_ratio": 0.85,           # Volume vs 20-day average
        "min_rel_strength_20d": -2.0,       # 20-day return minus SPY 20-day return (%)
        "earnings_blackout_days": 7,        # Days before upcoming earnings to skip entry
        "require_spy_above_sma50": True,    # Broad market regime guard
        "require_spy_above_sma20": False,   # Tightens automatically if market selloffs cause losses
        "ticker_cooldown_days": 14,         # Cooldown on a stock after losing money on it
    },
    # Scoring weights (sum roughly to 100)
    "weights": {
        "trend_alignment": 25.0,
        "pullback_value": 30.0,
        "volatility_fit": 20.0,
        "volume_quality": 15.0,
        "relative_strength": 10.0,
    },
    # Active ticker cooldowns: {"TICKER": "YYYY-MM-DD" (expiry date)}
    "cooldowns": {},
    # Sector penalty points from recent sector losses: {"Technology": 5.0}
    "sector_penalties": {},
    # Log of learned adjustments
    "learning_history": [],
}


class AdaptiveBrain:
    """Persists and evolves entry filters and scoring weights based on loss investigations."""

    # Safe guardrails so automated learning never drifts to impossible or reckless extremes
    BOUNDS = {
        "max_atr_pct": (2.5, 4.2),
        "min_atr_pct": (0.8, 1.8),
        "min_rsi": (30.0, 44.0),
        "max_rsi": (54.0, 65.0),
        "max_dist_above_sma20_pct": (2.0, 5.0),
        "min_dist_above_sma20_pct": (-4.5, -1.5),
        "min_volume_ratio": (0.75, 1.05),
        "min_rel_strength_20d": (-4.0, 0.0),
        "earnings_blackout_days": (5, 12),
    }

    def __init__(self, path=BRAIN_PATH):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if self.path.exists():
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            # Merge defaults for forward compatibility
            merged = json.loads(json.dumps(DEFAULT_ADAPTIVE_BRAIN))
            for k, v in loaded.items():
                if isinstance(v, dict) and isinstance(merged.get(k), dict):
                    merged[k].update(v)
                else:
                    merged[k] = v
            return merged
        self.data = json.loads(json.dumps(DEFAULT_ADAPTIVE_BRAIN))
        self.save()
        return self.data

    def save(self) -> None:
        self.data["updated_at"] = ny_now_iso()
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)

    @property
    def rules(self) -> dict[str, Any]:
        return self.data["rules"]

    @property
    def weights(self) -> dict[str, float]:
        return self.data["weights"]

    def is_on_cooldown(self, symbol: str, as_of_date: str | None = None) -> tuple[bool, str | None]:
        today = as_of_date or ny_today_str()
        expiry = self.data.get("cooldowns", {}).get(symbol)
        if expiry and expiry >= today:
            return True, expiry
        return False, None

    def set_cooldown(self, symbol: str, days: int | None = None, from_date: str | None = None) -> str:
        d = days or int(self.rules.get("ticker_cooldown_days", 14))
        base = datetime.strptime(from_date or ny_today_str(), "%Y-%m-%d")
        expiry = (base + timedelta(days=d)).strftime("%Y-%m-%d")
        self.data.setdefault("cooldowns", {})[symbol] = expiry
        return expiry

    def adjust_rule(self, key: str, delta: float, reason: str) -> tuple[Any, Any]:
        old_val = self.rules[key]
        new_val = old_val + delta
        if key in self.BOUNDS:
            lo, hi = self.BOUNDS[key]
            new_val = max(lo, min(hi, new_val))
        if isinstance(old_val, int):
            new_val = int(round(new_val))
        else:
            new_val = round(float(new_val), 3)
        self.rules[key] = new_val
        if new_val != old_val:
            self.record_lesson(f"Rule `{key}` adjusted {old_val} -> {new_val}: {reason}")
        return old_val, new_val

    def adjust_weight(self, key: str, delta: float, reason: str) -> None:
        old_val = self.weights.get(key, 20.0)
        new_val = max(5.0, min(45.0, old_val + delta))
        self.weights[key] = new_val
        # Normalize weights so total stays 100.0
        total = sum(self.weights.values())
        if total > 0:
            for k in self.weights:
                self.weights[k] = round((self.weights[k] / total) * 100.0, 1)
        if round(self.weights[key], 1) != round(old_val, 1):
            self.record_lesson(f"Weight `{key}` adjusted {old_val:.1f} -> {self.weights[key]:.1f}: {reason}")

    def add_sector_penalty(self, sector: str, points: float = 4.0) -> None:
        if not sector or sector == "Unknown":
            return
        cur = self.data.setdefault("sector_penalties", {}).get(sector, 0.0)
        self.data["sector_penalties"][sector] = round(min(15.0, cur + points), 1)

    def decay_sector_penalties(self) -> None:
        """Gently decays sector penalties and nudges overly tight thresholds 15% back toward baseline on winning trades."""
        penalties = self.data.get("sector_penalties", {})
        for sec in list(penalties.keys()):
            penalties[sec] = round(max(0.0, penalties[sec] - 1.5), 1)
            if penalties[sec] == 0.0:
                del penalties[sec]
        defaults = DEFAULT_ADAPTIVE_BRAIN["rules"]
        for k in ("max_atr_pct", "max_rsi", "max_dist_above_sma20_pct", "min_volume_ratio", "min_rel_strength_20d"):
            cur = float(self.rules[k])
            base = float(defaults[k])
            self.rules[k] = round(cur + (base - cur) * 0.15, 3)

    def record_lesson(self, summary: str) -> None:
        history = self.data.setdefault("learning_history", [])
        history.append({"timestamp": ny_now_iso(), "lesson": summary})
        # Keep most recent 100 lessons in JSON
        if len(history) > 100:
            self.data["learning_history"] = history[-100:]


class TradeJournal:
    """SQLite ledger tracking every trade, daily 3-trade limit, entry context, and loss post-mortems."""

    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    entry_time TEXT NOT NULL,
                    status TEXT NOT NULL, -- SUBMITTED, OPEN, CLOSED_WIN, CLOSED_LOSS, CANCELLED
                    quantity INTEGER NOT NULL,
                    entry_price REAL NOT NULL,
                    take_profit_price REAL NOT NULL,
                    stop_loss_price REAL NOT NULL,
                    notional_usd REAL NOT NULL,
                    parent_order_id INTEGER,
                    tp_order_id INTEGER,
                    sl_order_id INTEGER,
                    entry_score REAL,
                    sector TEXT,
                    entry_features_json TEXT,
                    exit_time TEXT,
                    exit_price REAL,
                    realized_pnl REAL,
                    realized_pct REAL,
                    exit_reason TEXT,
                    investigated INTEGER DEFAULT 0,
                    investigation_summary TEXT
                )
                """
            )
            conn.commit()

    def count_trades_on_date(self, trade_date: str | None = None) -> int:
        d = trade_date or ny_today_str()
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM trades
                WHERE trade_date = ? AND status != 'CANCELLED'
                """,
                (d,),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def get_active_symbols(self) -> set[str]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT symbol FROM trades WHERE status IN ('SUBMITTED', 'OPEN')"
            ).fetchall()
            return {r["symbol"] for r in rows}

    def get_active_trades(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM trades WHERE status IN ('SUBMITTED', 'OPEN') ORDER BY id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def record_entry(
        self,
        symbol: str,
        quantity: int,
        entry_price: float,
        take_profit_price: float,
        stop_loss_price: float,
        parent_order_id: int | None,
        tp_order_id: int | None,
        sl_order_id: int | None,
        entry_score: float,
        sector: str,
        entry_features: dict[str, Any],
        trade_date: str | None = None,
        status: str = "SUBMITTED",
    ) -> int:
        d = trade_date or ny_today_str()
        notional = round(quantity * entry_price, 2)
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO trades (
                    symbol, trade_date, entry_time, status, quantity,
                    entry_price, take_profit_price, stop_loss_price, notional_usd,
                    parent_order_id, tp_order_id, sl_order_id,
                    entry_score, sector, entry_features_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    d,
                    ny_now_iso(),
                    status,
                    quantity,
                    entry_price,
                    take_profit_price,
                    stop_loss_price,
                    notional,
                    parent_order_id,
                    tp_order_id,
                    sl_order_id,
                    round(entry_score, 2),
                    sector,
                    json.dumps(entry_features),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def mark_open(self, trade_id: int, fill_price: float | None = None) -> None:
        with self._conn() as conn:
            if fill_price and fill_price > 0:
                conn.execute(
                    "UPDATE trades SET status = 'OPEN', entry_price = ?, notional_usd = ROUND(quantity * ?, 2) WHERE id = ?",
                    (fill_price, fill_price, trade_id),
                )
            else:
                conn.execute("UPDATE trades SET status = 'OPEN' WHERE id = ?", (trade_id,))
            conn.commit()

    def mark_cancelled(self, trade_id: int, reason: str = "Order cancelled/unfilled") -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE trades SET status = 'CANCELLED', exit_time = ?, exit_reason = ? WHERE id = ?",
                (ny_now_iso(), reason, trade_id),
            )
            conn.commit()

    def close_trade(
        self,
        trade_id: int,
        exit_price: float,
        exit_reason: str,
        exit_time: str | None = None,
    ) -> dict[str, Any]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
            if not row:
                raise ValueError(f"Trade {trade_id} not found")
            entry_price = float(row["entry_price"])
            qty = int(row["quantity"])
            pnl = round((exit_price - entry_price) * qty, 2)
            pct = round(((exit_price / entry_price) - 1.0) * 100.0, 2)
            status = "CLOSED_WIN" if pnl >= 0 else "CLOSED_LOSS"
            conn.execute(
                """
                UPDATE trades
                SET status = ?, exit_time = ?, exit_price = ?, realized_pnl = ?, realized_pct = ?, exit_reason = ?
                WHERE id = ?
                """,
                (status, exit_time or ny_now_iso(), round(exit_price, 2), pnl, pct, exit_reason, trade_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
            return dict(updated)

    def get_uninvestigated_losses(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM trades WHERE status = 'CLOSED_LOSS' AND investigated = 0 ORDER BY id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_investigated(self, trade_id: int, summary: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE trades SET investigated = 1, investigation_summary = ? WHERE id = ?",
                (summary, trade_id),
            )
            conn.commit()
