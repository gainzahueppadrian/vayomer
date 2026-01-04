from src.ibkr.contract import create_stock_contract, create_option_contract
from src.ibkr.client import IBClient
from ibapi.order import Order
from src.math.greeks import calculate_greeks
import datetime
import random

class WheelStrategy:
    def __init__(self, ib_client: IBClient):
        self.ib = ib_client
        self.target_allocation = 0.1 # Max 10% per trade
        self.min_days = 0
        self.max_days = 7

    def scan_opportunities(self, symbol_list):
        """
        Scan for high IV stocks and select put options to sell.
        """
        opportunities = []
        for symbol in symbol_list:
            # Generate expiry
            days = random.randint(self.min_days, self.max_days)
            expiry_date = datetime.datetime.now() + datetime.timedelta(days=days)
            expiry_str = expiry_date.strftime("%Y%m%d")

            # Determine Strike
            strike = self.find_optimal_strike(symbol, expiry_str)

            if strike:
                opportunities.append({
                    "symbol": symbol,
                    "action": "SELL_PUT",
                    "strike": strike,
                    "expiry": expiry_str
                })
        return opportunities

    def find_optimal_strike(self, symbol, expiry_date_str, target_delta=-0.30):
        # 1. Get Current Price
        contract = create_stock_contract(symbol)
        S = self.ib.get_price_sync(contract)
        if S is None:
            print(f"Could not get price for {symbol}")
            return None

        # 2. Calculate T
        try:
            expiry_date = datetime.datetime.strptime(expiry_date_str, "%Y%m%d")
        except ValueError:
            return None

        now = datetime.datetime.now()
        delta_days = (expiry_date - now).days
        if delta_days < 0: delta_days = 0
        T = delta_days / 365.0
        if T < 0.001: T = 0.001

        # 3. Search for Strike
        # TODO: Fetch real IV from IBKR (e.g. reqMktData with generic tick list 100, 101, 104, 106)
        # For now, we assume a high IV (50%) as we scan for opportunities, but this should be refined.
        r = 0.05
        sigma = 0.5 # Assumed IV

        # Search down from Spot Price
        # Step size logic:
        # Price < 10 -> 0.5
        # Price < 100 -> 1.0
        # Price >= 100 -> 5.0 (Simplified standard strikes)
        if S < 10:
            step = 0.5
        elif S < 100:
            step = 1.0
        else:
            step = 5.0

        # Start at ATM
        current_strike = float(int(S))
        if step >= 1:
             current_strike = float(int(S / step) * step)
        else:
             current_strike = round(S * 2) / 2.0

        previous_strike = current_strike
        previous_diff = 1.0

        # Iterate downwards (OTM for Puts)
        # Limit search to reasonable range
        while current_strike > S * 0.5:
            greeks = calculate_greeks('put', S, current_strike, T, r, sigma)
            delta = greeks['delta']

            # Delta for Put is negative.
            # ATM ~ -0.5. OTM -> 0.
            # We want -0.30.
            # As Strike DECREASES, Delta INCREASES (becomes less negative, closer to 0).

            if delta > target_delta:
                # We crossed the target (-0.30) from below (more negative side).
                # previous_strike was < -0.30 (e.g. -0.35)
                # current_strike is > -0.30 (e.g. -0.25)

                diff_current = abs(delta - target_delta)
                if diff_current < previous_diff:
                    return current_strike
                else:
                    return previous_strike

            previous_diff = abs(delta - target_delta)
            previous_strike = current_strike
            current_strike -= step

        return previous_strike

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
        order.lmtPrice = 1.0 # Mock price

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
