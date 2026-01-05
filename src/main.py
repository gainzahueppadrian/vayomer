import time
import argparse
import random
import datetime
from src.ibkr.client import IBClient
from src.ibkr.mock_client import MockIBClient
from src.ibkr.contract import create_option_contract
from src.strategy.wheel import WheelStrategy
from src.ai.agent import Agent, OptionsTradingEnv
from src.risk.manager import RiskManager
from src.market_math.greeks import calculate_greeks

def main():
    parser = argparse.ArgumentParser(description="Wheel Strategy Trading Bot")
    parser.add_argument('--mode', choices=['live', 'paper', 'mock'], default='mock', help='Trading mode')
    args = parser.parse_args()

    print(f"Starting Wheel Strategy Bot in {args.mode} mode...")

    # 1. Initialize Client
    if args.mode == 'mock':
        client = MockIBClient()
    else:
        client = IBClient()

    client.connect_and_run()

    # 2. Initialize Strategy and Risk
    strategy = WheelStrategy(client)
    risk_manager = RiskManager()

    # 3. Initialize AI (Optional: Load weights)
    env = OptionsTradingEnv()
    agent = Agent(env.state_dim, env.action_dim)

    # 4. Main Loop
    try:
        symbols = ["AAPL", "TSLA", "AMD", "NVDA"] # Watchlist

        while True:
            print("\n--- Scanning Cycle ---")

            # AI Decision
            state = env.reset()
            ai_action_idx = agent.act(state)
            ai_actions = ["HOLD", "SELL_PUT", "BUY_BACK_PUT", "SELL_CALL", "BUY_BACK_CALL"]
            ai_decision = ai_actions[ai_action_idx]
            print(f"AI Market Sentiment/Decision: {ai_decision}")

            if ai_decision == "HOLD":
                print("AI recommends Holding. Skipping this cycle.")
                time.sleep(5)
                continue

            # Strategy Execution
            opportunities = strategy.scan_opportunities(symbols)
            for i, opp in enumerate(opportunities):
                print(f"Analyzing opportunity: {opp['symbol']}")

                # Fetch Real Data
                K = opp['strike']
                expiry_str = opp['expiry']

                # Create option contract to fetch data
                opt_contract = create_option_contract(opp['symbol'], expiry_str, K, "P") # assuming Put for now as per scan_opportunities

                # Use a unique reqId. In real app, manage this better.
                reqId = 1000 + i

                market_data = client.get_market_data_sync(opt_contract, reqId)

                if market_data and 'impliedVol' in market_data:
                    sigma = market_data['impliedVol']
                    S = market_data.get('undPrice', 100.0) # Use underlying price if available, else 100
                    if S == 0: S = 100.0 # Fallback
                    print(f"Fetched Real Data: IV={sigma}, Spot={S}")
                else:
                    print("Could not fetch real market data, using defaults.")
                    S = 100 # Spot Price (Mock)
                    sigma = 0.2 # IV (Mock)

                # Calculate time to expiry in years
                expiry_date = datetime.datetime.strptime(expiry_str, "%Y%m%d")
                days_to_expiry = (expiry_date - datetime.datetime.now()).days
                T = max(days_to_expiry / 365.0, 0.001)
                r = 0.05 # Risk free rate

                # Calculate Greeks (re-calculate using fetch inputs, though IBKR gives them too)
                greeks = calculate_greeks('put', S, K, T, r, sigma)
                print(f"Calculated Greeks: {greeks}")

                risk_ok, risk_msg = risk_manager.check_risk(greeks)

                if risk_ok:
                    # Filter by AI decision if applicable
                    if ai_decision == "SELL_PUT" or ai_decision == "SELL_CALL":
                         # Note: simplistic mapping, real logic would be more granular
                         strategy.execute_wheel(opp)
                    else:
                         print(f"Strategy signal exists but AI says {ai_decision}. Monitoring.")
                else:
                    print(f"Skipping {opp['symbol']} due to risk: {risk_msg}")

            time.sleep(5) # Wait before next scan

    except KeyboardInterrupt:
        print("Stopping bot...")
    finally:
        client.disconnect()

if __name__ == "__main__":
    main()
