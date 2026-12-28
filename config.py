from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"

DATA_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "trading_journal.db"
BRAIN_PATH = DATA_DIR / "adaptive_brain.json"
LOSS_REPORT_PATH = REPORTS_DIR / "loss_investigations.md"

# IBKR Connection Settings (IB Gateway Paper = 4002, IB Gateway Live = 4001)
IB_HOST = "127.0.0.1"
IB_PORT = 4002
IB_CLIENT_ID = 7

# Hard User Rules
TRADE_SIZE_USD = 2000.00      # Fixed $2,000 max allocation per trade
TAKE_PROFIT_PCT = 0.15        # +15% Take-Profit ("stop win")
STOP_LOSS_PCT = 0.05          # -5% Stop-Loss ("stop lose")
MAX_TRADES_PER_DAY = 3        # Max 3 new trades per calendar trading day
MAX_OPEN_POSITIONS = 12       # Safety cap on total concurrent swing positions

# Liquid US Large/Mid-Cap Universe across diverse sectors (all < $2,000/share)
DEFAULT_UNIVERSE = [
    # Tech & Semis
    "AAPL", "MSFT", "NVDA", "AMD", "AVGO", "ORCL", "CRM", "ADBE", "QCOM", "AMAT",
    "MU", "PANW", "CRWD", "ANET", "INTU", "TXN", "NOW", "IBM", "CSCO", "PLTR",
    # Communication & Consumer Internet
    "GOOGL", "META", "AMZN", "NFLX", "UBER", "ABNB", "DIS", "TMUS",
    # Consumer & Retail
    "COST", "WMT", "HD", "LOW", "TJX", "NKE", "SBUX", "MCD", "CMG", "LULU",
    # Financials & Payments
    "JPM", "BAC", "GS", "MS", "V", "MA", "AXP", "BLK", "SCHW", "PYPL",
    # Healthcare & Biotech
    "LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ISRG", "AMGN", "GILD", "VRTX",
    # Industrials, Energy & Defense
    "CAT", "DE", "GE", "HON", "UNP", "RTX", "LMT", "ETN", "XOM", "CVX", "COP",
]
