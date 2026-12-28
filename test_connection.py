import asyncio
from ib_async import IB, Stock

HOST = "127.0.0.1"
PORT = 4002  # Default IB Gateway Paper Trading port
CLIENT_ID = 1


async def main():
    ib = IB()
    try:
        print(f"Connecting to IB Gateway at {HOST}:{PORT} (clientId={CLIENT_ID})...")
        await ib.connectAsync(HOST, PORT, clientId=CLIENT_ID, timeout=10)
        print("Connected successfully!")
        print(f"Managed accounts: {ib.managedAccounts()}")

        summary = await ib.accountSummaryAsync()
        key_tags = {"NetLiquidation", "TotalCashValue", "BuyingPower", "UnrealizedPnL"}
        print("\nAccount Summary:")
        for item in summary:
            if item.tag in key_tags:
                print(f"  {item.tag}: {item.value} {item.currency}")

        positions = ib.positions()
        print(f"\nOpen Positions ({len(positions)}):")
        for pos in positions:
            print(f"  {pos.contract.symbol}: {pos.position} shares @ avg {pos.avgCost}")

        # Quick contract qualification test for AAPL
        aapl = Stock("AAPL", "SMART", "USD")
        qualified = await ib.qualifyContractsAsync(aapl)
        if qualified:
            print(f"\nQualified sample contract: {qualified[0].symbol} (conId={qualified[0].conId})")
    finally:
        if ib.isConnected():
            ib.disconnect()
            print("\nDisconnected cleanly.")


if __name__ == "__main__":
    asyncio.run(main())
