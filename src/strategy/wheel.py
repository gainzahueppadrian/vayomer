from src.ibkr.contract import create_stock_contract, create_option_contract
from src.ibkr.client import IBClient
from src.math.black_scholes import implied_volatility
from src.math.greeks import calculate_greeks
from ibapi.order import Order
import datetime
import random
import math

class WheelStrategy:
    def __init__(self, ib_client: IBClient):
        self.ib = ib_client
        self.target_allocation = 0.1 # Max 10% per trade
        self.min_days = 0
        self.max_days = 7
        self.risk_free_rate = 0.05 # Assume 5% for now

    def scan_opportunities(self, symbol_list):
        """
        Scan for high IV stocks and select put options to sell.
        """
        opportunities = []
        for symbol in symbol_list:
            print(f"Scanning {symbol}...")

            # 1. Get Stock Price
            stock_contract = create_stock_contract(symbol)
            stock_price = self.ib.get_market_data_sync(stock_contract)

            if stock_price is None or stock_price <= 0:
                print(f"Could not get price for {symbol}")
                continue

            print(f"Price for {symbol}: {stock_price}")

            # 2. Identify Potential Strikes (Sell Put OTM)
            # Scan strikes from 90% to 100% of spot price
            strikes = []
            start_strike = math.floor(stock_price * 0.90)
            end_strike = math.ceil(stock_price * 1.00)

            for k in range(start_strike, end_strike + 1):
                strikes.append(k)

            # Target Expiry: ~7 days out
            expiry_date = datetime.datetime.now() + datetime.timedelta(days=7)
            expiry_str = expiry_date.strftime("%Y%m%d")

            # 3. Analyze Options
            best_opp = None

            # Prioritize strikes closer to 0.30 Delta (usually around 95-98% for high IV)
            # We process all, but we can pick best.

            for strike in strikes:
                # Create Option Contract
                opt_contract = create_option_contract(symbol, expiry_str, strike, "P")

                # Get Option Price
                opt_price = self.ib.get_market_data_sync(opt_contract, timeout=1) # Short timeout for scanning
                if opt_price is None or opt_price <= 0.01: # Filter out worthless options
                    continue

                # Calculate IV
                T = 7 / 365.0 # 7 days
                iv = implied_volatility("put", opt_price, stock_price, strike, T, self.risk_free_rate)

                # Calculate Delta
                greeks = calculate_greeks("put", stock_price, strike, T, self.risk_free_rate, iv)
                delta = greeks["delta"]

                print(f"  Strike: {strike}, Price: {opt_price}, IV: {iv:.2f}, Delta: {delta:.2f}")

                # 4. Filter
                # Criteria: Delta between -0.40 and -0.15, IV > 0.20 (20%)
                if -0.40 <= delta <= -0.15 and iv > 0.20:
                    # Found a candidate
                    # Pick the one closest to -0.30 Delta
                    current_opp = {
                        "symbol": symbol,
                        "action": "SELL_PUT",
                        "strike": strike,
                        "expiry": expiry_str,
                        "iv": iv,
                        "delta": delta,
                        "premium": opt_price
                    }

                    if best_opp is None:
                        best_opp = current_opp
                    else:
                        # Compare with existing best. Closer to -0.30 delta wins
                        if abs(current_opp['delta'] - (-0.30)) < abs(best_opp['delta'] - (-0.30)):
                            best_opp = current_opp

            if best_opp:
                opportunities.append(best_opp)

        return opportunities

    def execute_wheel(self, opportunity):
        """
        Main logic for The Wheel.
        1. Check if we own the stock.
        2. If yes, Sell Call (Covered Call).
        3. If no, Sell Put (Cash Secured Put).
        """
        symbol = opportunity['symbol']
        strike = opportunity['strike']
        expiry = opportunity['expiry']

        position = self.get_position(symbol)

        if position and position > 0:
            print(f"We own {symbol}. Selling Covered Call.")
            self.sell_covered_call(symbol, expiry, strike)
        else:
            print(f"We do not own {symbol}. Selling Put.")
            self.sell_put(symbol, expiry, strike)

    def get_position(self, symbol):
        """
        Check existing positions from IB client.
        """
        for acct, contract, pos, avgCost in self.ib.positions:
            if contract.symbol == symbol and contract.secType == "STK":
                return pos
        return 0

    def sell_put(self, symbol, expiry, strike):
        # 3. Place Limit Order
        contract = create_option_contract(symbol, expiry, strike, "P")
        order = Order()
        order.action = "SELL"
        order.orderType = "LMT"
        order.totalQuantity = 1
        order.lmtPrice = 1.0 # Mock price - in real usage should be based on Bid/Ask

        self.ib.place_order(contract, order)
        print(f"Placed Sell Put order for {symbol} Expiry:{expiry} Strike:{strike}")

    def sell_covered_call(self, symbol, expiry, strike):
        # 3. Place Limit Order
        contract = create_option_contract(symbol, expiry, strike, "C")
        order = Order()
        order.action = "SELL"
        order.orderType = "LMT"
        order.totalQuantity = 1
        order.lmtPrice = 1.0 # Mock price

        self.ib.place_order(contract, order)
        print(f"Placed Sell Covered Call order for {symbol} Expiry:{expiry} Strike:{strike}")
