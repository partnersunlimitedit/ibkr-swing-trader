import asyncio
import math
from typing import Any

import yfinance as yf
from ib_async import IB, StartupFetch, StartupFetchALL, Stock

from config import (
    IB_CLIENT_ID,
    IB_HOST,
    IB_PORT,
    MAX_OPEN_POSITIONS,
    MAX_TRADES_PER_DAY,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    TRADE_SIZE_USD,
)
from journal import AdaptiveBrain, TradeJournal
from screener import TradeCandidate


def _valid_price(val: Any) -> bool:
    try:
        f = float(val)
        return not math.isnan(f) and 0.0 < f < 1e7
    except Exception:
        return False


class IBKRSwingBroker:
    """Manages IB Gateway connection, position/execution sync, and atomic +15%/-5% GTC bracket orders."""

    def __init__(
        self,
        journal: TradeJournal,
        brain: AdaptiveBrain,
        host: str = IB_HOST,
        port: int = IB_PORT,
        client_id: int = IB_CLIENT_ID,
    ):
        self.journal = journal
        self.brain = brain
        self.host = host
        self.port = port
        self.client_id = client_id
        self.ib = IB()
        self.last_errors: list[tuple[int, int, str]] = []
        self.ib.errorEvent += self._on_ib_error

    def _on_ib_error(self, reqId: int, errorCode: int, errorString: str, contract: Any) -> None:
        # Ignore informational farm connection notifications (2104, 2106, 2158, 10167 delayed data info)
        if errorCode not in {2104, 2106, 2107, 2158, 10167}:
            self.last_errors.append((reqId, errorCode, errorString))

    async def connect(self) -> None:
        # Only fetch positions & account updates on handshake so Read-Only API mode or ReqConfig(108) never blocks
        fetch_mask = StartupFetch.POSITIONS | StartupFetch.ACCOUNT_UPDATES
        await self.ib.connectAsync(
            self.host,
            self.port,
            clientId=self.client_id,
            timeout=6,
            fetchFields=fetch_mask,
        )
        # Request open orders & executions with a short timeout (in Read-Only API mode IB Gateway ignores order requests)
        for coro in (self.ib.reqOpenOrdersAsync(), self.ib.reqExecutionsAsync()):
            try:
                await asyncio.wait_for(coro, timeout=3.0)
            except Exception:
                pass
        # Type 3 = Delayed market data fallback if live US equities subscription isn't purchased
        self.ib.reqMarketDataType(3)

    def disconnect(self) -> None:
        if self.ib.isConnected():
            self.ib.disconnect()

    async def get_account_overview(self) -> dict[str, Any]:
        try:
            summary = await asyncio.wait_for(self.ib.accountSummaryAsync(), timeout=5.0)
        except Exception:
            summary = []
        wanted = {"NetLiquidation", "TotalCashValue", "BuyingPower", "UnrealizedPnL", "RealizedPnL"}
        out: dict[str, Any] = {"accounts": self.ib.managedAccounts()}
        for item in summary:
            if item.tag in wanted and item.currency in ("USD", "BASE", ""):
                out[item.tag] = float(item.value)
        out["positions"] = [
            {
                "symbol": p.contract.symbol,
                "position": float(p.position),
                "avgCost": round(float(p.avgCost), 2),
            }
            for p in self.ib.positions()
            if float(p.position) != 0
        ]
        out["open_orders"] = [
            {
                "orderId": t.order.orderId,
                "symbol": t.contract.symbol,
                "action": t.order.action,
                "totalQuantity": float(t.order.totalQuantity),
                "orderType": t.order.orderType,
                "lmtPrice": getattr(t.order, "lmtPrice", None),
                "auxPrice": getattr(t.order, "auxPrice", None),
                "tif": t.order.tif,
                "status": t.orderStatus.status,
            }
            for t in self.ib.openTrades()
        ]
        return out

    async def sync_trades_with_broker(self) -> list[dict[str, Any]]:
        """
        Reconciles local SQLite active trades against IBKR open positions, open orders, and executions.
        Returns list of newly closed trades so LossInvestigator can analyze any losing trade immediately.
        """
        ib_positions = {
            p.contract.symbol: float(p.position)
            for p in self.ib.positions()
            if float(p.position) > 0
        }
        open_order_ids = {t.order.orderId for t in self.ib.openTrades()}
        fills = self.ib.fills()

        newly_closed: list[dict[str, Any]] = []
        for tr in self.journal.get_active_trades():
            sym = tr["symbol"]
            tid = int(tr["id"])
            status = tr["status"]
            parent_id = tr.get("parent_order_id")

            # Case 1: Trade was SUBMITTED — check if filled into an open position or still working
            if status == "SUBMITTED":
                if sym in ib_positions:
                    # Find actual buy fill price if available
                    buy_fills = [
                        f.execution.price
                        for f in fills
                        if f.contract.symbol == sym and f.execution.side.upper() == "BOT"
                    ]
                    fill_px = float(buy_fills[-1]) if buy_fills else None
                    self.journal.mark_open(tid, fill_price=fill_px)
                elif parent_id and parent_id not in open_order_ids:
                    # Neither in positions nor in open orders -> check if bought AND sold in same session
                    sell_fills = [
                        f.execution.price
                        for f in fills
                        if f.contract.symbol == sym and f.execution.side.upper() == "SLD"
                    ]
                    if sell_fills:
                        closed = self._finalize_close(tid, float(sell_fills[-1]), "Bracket child filled")
                        newly_closed.append(closed)
                    else:
                        self.journal.mark_cancelled(tid, "Parent entry order expired or cancelled unfilled")

            # Case 2: Trade was OPEN — check if position is now flat (TP +15% or SL -5% triggered!)
            elif status == "OPEN" and sym not in ib_positions:
                sell_fills = [
                    f.execution.price
                    for f in fills
                    if f.contract.symbol == sym and f.execution.side.upper() == "SLD"
                ]
                if sell_fills:
                    exit_px = float(sell_fills[-1])
                else:
                    # Fallback if closed in a prior session outside today's execution buffer
                    exit_px = self._estimate_exit_from_history(tr)

                reason = (
                    "Take-Profit (+15%) hit"
                    if exit_px >= float(tr["entry_price"])
                    else "Stop-Loss (-5%) hit"
                )
                closed = self._finalize_close(tid, exit_px, reason)
                newly_closed.append(closed)

        return newly_closed

    def _finalize_close(self, trade_id: int, exit_price: float, reason: str) -> dict[str, Any]:
        closed = self.journal.close_trade(trade_id, exit_price=exit_price, exit_reason=reason)
        self.brain.data["stats"]["total_closed"] = int(self.brain.data["stats"].get("total_closed", 0)) + 1
        if closed["status"] == "CLOSED_WIN":
            self.brain.data["stats"]["wins"] = int(self.brain.data["stats"].get("wins", 0)) + 1
            self.brain.decay_sector_penalties()
        else:
            self.brain.data["stats"]["losses"] = int(self.brain.data["stats"].get("losses", 0)) + 1
        self.brain.save()
        return closed

    def _estimate_exit_from_history(self, tr: dict[str, Any]) -> float:
        try:
            df = yf.download(tr["symbol"], period="1mo", interval="1d", auto_adjust=True, progress=False)
            if not df.empty:
                after = df.loc[df.index >= str(tr["trade_date"])[:10]]
                tp = float(tr["take_profit_price"])
                sl = float(tr["stop_loss_price"])
                for _, row in after.iterrows():
                    lo = float(row["Low"].iloc[0]) if hasattr(row["Low"], "iloc") else float(row["Low"])
                    hi = float(row["High"].iloc[0]) if hasattr(row["High"], "iloc") else float(row["High"])
                    if lo <= sl:
                        return sl
                    if hi >= tp:
                        return tp
                last_c = after["Close"].iloc[-1]
                return float(last_c.iloc[0]) if hasattr(last_c, "iloc") else float(last_c)
        except Exception:
            pass
        return float(tr["stop_loss_price"])

    async def get_reference_entry_price(self, contract: Stock, fallback_price: float) -> float:
        """Tries IBKR live/delayed quote first; falls back cleanly to latest market close when off-hours."""
        try:
            ticker = self.ib.reqMktData(contract, "", snapshot=True, regulatorySnapshot=False)
            for _ in range(12):
                await asyncio.sleep(0.25)
                for candidate_px in (ticker.ask, ticker.last, ticker.close):
                    if _valid_price(candidate_px):
                        # Guard against wide off-hours ask quotes (>1.5% away from last close)
                        px = float(candidate_px)
                        if abs(px / fallback_price - 1.0) <= 0.02:
                            return round(px, 2)
        except Exception:
            pass
        return round(fallback_price, 2)

    async def place_bracket_swing_trade(self, candidate: TradeCandidate) -> dict[str, Any]:
        """
        Places an atomic $2,000 IBKR Bracket Order:
          - Parent: BUY Limit (DAY)
          - Child 1: SELL Limit at +15% (GTC)
          - Child 2: SELL Stop at -5% (GTC)
        """
        # Re-verify hard caps right before submitting
        trades_today = self.journal.count_trades_on_date()
        if trades_today >= MAX_TRADES_PER_DAY:
            return {"placed": False, "symbol": candidate.symbol, "reason": f"Daily cap ({MAX_TRADES_PER_DAY}) reached"}

        ib_pos_symbols = {p.contract.symbol for p in self.ib.positions() if float(p.position) != 0}
        ib_open_symbols = {t.contract.symbol for t in self.ib.openTrades()}
        if len(ib_pos_symbols | ib_open_symbols) >= MAX_OPEN_POSITIONS:
            return {"placed": False, "symbol": candidate.symbol, "reason": f"Max open positions ({MAX_OPEN_POSITIONS}) reached"}

        if candidate.symbol in ib_pos_symbols or candidate.symbol in ib_open_symbols:
            return {"placed": False, "symbol": candidate.symbol, "reason": "Already holding or working order on symbol"}

        contract = Stock(candidate.symbol, "SMART", "USD")
        qualified = await self.ib.qualifyContractsAsync(contract)
        if not qualified:
            return {"placed": False, "symbol": candidate.symbol, "reason": "Failed to qualify IBKR contract"}
        contract = qualified[0]

        entry_price = await self.get_reference_entry_price(contract, candidate.suggested_entry)
        qty = int(TRADE_SIZE_USD // entry_price)
        if qty < 1:
            return {"placed": False, "symbol": candidate.symbol, "reason": f"Share price ${entry_price:.2f} exceeds ${TRADE_SIZE_USD:.0f}"}

        tp_price = round(entry_price * (1.0 + TAKE_PROFIT_PCT), 2)
        sl_price = round(entry_price * (1.0 - STOP_LOSS_PCT), 2)

        self.last_errors.clear()
        bracket = self.ib.bracketOrder(
            action="BUY",
            quantity=qty,
            limitPrice=entry_price,
            takeProfitPrice=tp_price,
            stopLossPrice=sl_price,
        )
        # Crucial for multi-day swing trading:
        # - Parent BUY Limit: DAY, Regular Hours only (deep liquidity, tight 1c spreads)
        # - +15% Take-Profit Limit: GTC + Extended Hours ON (outsideRth=True) to cash in pre-market/after-hours spikes!
        # - -5% Stop-Loss: GTC + Regular Hours ONLY (outsideRth=False) so thin overnight wicks never fake-stop us out!
        bracket.parent.tif = "DAY"
        bracket.parent.outsideRth = False
        bracket.takeProfit.tif = "GTC"
        bracket.takeProfit.outsideRth = True
        bracket.stopLoss.tif = "GTC"
        bracket.stopLoss.outsideRth = False

        trades = []
        for o in bracket:
            trades.append(self.ib.placeOrder(contract, o))

        # Wait briefly for IB Gateway to validate & acknowledge the bracket
        await asyncio.sleep(1.5)

        parent_status = trades[0].orderStatus.status
        fatal_errors = [err for err in self.last_errors if err[1] in {201, 202, 321, 10268, 10269}]
        if parent_status in {"Cancelled", "Inactive", "ApiCancelled"} or fatal_errors:
            err_msg = fatal_errors[0][2] if fatal_errors else f"Order status={parent_status}"
            return {
                "placed": False,
                "symbol": candidate.symbol,
                "reason": f"IBKR rejected order: {err_msg} (check Read-Only API setting in IB Gateway if Error 321/201)",
            }

        trade_id = self.journal.record_entry(
            symbol=candidate.symbol,
            quantity=qty,
            entry_price=entry_price,
            take_profit_price=tp_price,
            stop_loss_price=sl_price,
            parent_order_id=bracket.parent.orderId,
            tp_order_id=bracket.takeProfit.orderId,
            sl_order_id=bracket.stopLoss.orderId,
            entry_score=candidate.score,
            sector=candidate.sector,
            entry_features=candidate.features,
            status="OPEN" if parent_status == "Filled" else "SUBMITTED",
        )

        return {
            "placed": True,
            "trade_id": trade_id,
            "symbol": candidate.symbol,
            "quantity": qty,
            "entry_price": entry_price,
            "notional_usd": round(qty * entry_price, 2),
            "take_profit_price": tp_price,
            "stop_loss_price": sl_price,
            "parent_order_id": bracket.parent.orderId,
            "tp_order_id": bracket.takeProfit.orderId,
            "sl_order_id": bracket.stopLoss.orderId,
            "ib_status": parent_status,
        }
