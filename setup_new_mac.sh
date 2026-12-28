#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="$HOME/.gemini/antigravity/scratch/ibkr-swing-trader"
SIDECAR_DIR="$HOME/.gemini/config/sidecars/ibkr-daily-swing-trader"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Setting up IBKR Auto Swing Trader on $(hostname) ==="
mkdir -p "$TARGET_DIR" "$SIDECAR_DIR"

# Copy project files if running from an extracted folder outside TARGET_DIR
if [ "$SCRIPT_DIR" != "$TARGET_DIR" ]; then
  cp -R "$SCRIPT_DIR/"* "$TARGET_DIR/"
fi

cd "$TARGET_DIR"

echo "1. Creating Python virtual environment and installing dependencies..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo "2. Installing IBKR Daily Swing Trader automation config for $HOME..."
cat > "$SIDECAR_DIR/sidecar.json" <<EOF
{
  "builtin": "schedule",
  "args": [
    "CRON_TZ=America/New_York 30 10,13,15 * * 1-5",
    "--reuse-conversation",
    "agentapi",
    "new-conversation",
    "--model=pro",
    "--",
    "Run the US stock auto swing trading checkpoint (scheduled 3x per US session at 10:30 AM, 1:30 PM, and 3:30 PM ET) in $TARGET_DIR:\n1. Execute \`$TARGET_DIR/.venv/bin/python -u $TARGET_DIR/bot.py status\` to verify the IB Gateway connection on 127.0.0.1:4002, sync open positions/orders, and trigger automatic loss investigations on any newly closed losing trades. (If IB Gateway is disconnected or closed, run \`bot.py scan --offline\` and notify the user that IB Gateway was offline so orders were skipped.)\n2. If any losing trades were newly closed since the last checkpoint, inspect \`$TARGET_DIR/reports/loss_investigations.md\` and \`$TARGET_DIR/data/adaptive_brain.json\`, search recent news on the losing ticker if helpful to verify the root cause, and confirm or refine the learned filter adjustments in \`adaptive_brain.json\` before picking new trades.\n3. Execute \`$TARGET_DIR/.venv/bin/python -u $TARGET_DIR/bot.py trade\` to screen the US stock universe and submit atomic USD \$2,000 GTC bracket orders (+15% take-profit GTC limit with Extended-Hours \`outsideRth=True\`, -5% stop-loss GTC stop in Regular Hours \`outsideRth=False\`) using any remaining daily slots within the strict 3-trades-per-day cap in \`$TARGET_DIR/data/trading_journal.db\`.\n4. Report a concise checkpoint update: IBKR account balance & open positions, daily trade slots used (X/3), any loss investigations & rule updates applied, and any new bracket orders submitted."
  ],
  "restart_policy": "always",
  "display_name": "IBKR Daily Swing Trader",
  "description": "Weekdays (Mon-Fri) at 10:30 AM, 1:30 PM, and 3:30 PM America/New_York (post-open shakeout, mid-day pullback peak, and pre-close overnight-drift window), syncs IBKR trades, investigates losses, and places up to 3 \$2,000 swing bracket orders/day (+15% Ext-Hours TP / -5% RTH SL).",
  "agent_permissions": {
    "workspace_uris": [
      "file://$TARGET_DIR"
    ],
    "access_grants": [
      "command($TARGET_DIR/.venv/bin/python)",
      "read_file($TARGET_DIR)",
      "write_file($TARGET_DIR)"
    ]
  }
}
EOF

echo ""
echo "=== Setup Complete! ==="
echo "Project installed at : $TARGET_DIR"
echo "Automation installed : $SIDECAR_DIR/sidecar.json"
echo ""
echo "Next steps on this 24/7 Mac:"
echo "  1. Open IB Gateway -> Log into Paper Trading (IB API) -> Uncheck 'Read-Only API' (port 4002) & enable Auto-Restart."
echo "  2. Test connection: $TARGET_DIR/.venv/bin/python -u $TARGET_DIR/bot.py status"
echo "  3. In Antigravity -> Scheduled Tasks (Automations), enable 'IBKR Daily Swing Trader' on THIS Mac (and disable it on your old MacBook)."
