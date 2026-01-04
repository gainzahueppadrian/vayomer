import unittest
import datetime
from src.strategy.wheel import WheelStrategy
from src.ibkr.mock_client import MockIBClient
from src.math.black_scholes import black_scholes_price

class TestStrategy(unittest.TestCase):
    def setUp(self):
        self.client = MockIBClient()
        self.strategy = WheelStrategy(self.client)

    def test_scan_opportunities(self):
        # Setup Mock Data
        # Stock Price: 100
        # Strike: 98 (Closer to ATM to get higher delta)
        # S=100, K=98, T=7/365, r=0.05, IV=0.30

        S = 100
        K = 98
        T = 7 / 365.0
        r = 0.05
        target_iv = 0.30

        # Calculate option price that yields this IV
        opt_price = black_scholes_price("put", S, K, T, r, target_iv)

        # Configure Mock Client
        self.client.mock_prices["AAPL"] = S

        # The strategy calculates expiry as today + 7 days
        # We need to make sure the strategy checks strike 98
        # Strategy scans 90 to 100. 98 is in range.

        opt_key = f"AAPL_OPT_P_{K}"
        self.client.mock_prices[opt_key] = opt_price

        opps = self.strategy.scan_opportunities(["AAPL"])

        # Debugging if empty
        if len(opps) == 0:
            print("No opportunities found. Check logs above.")

        self.assertEqual(len(opps), 1)
        self.assertEqual(opps[0]['symbol'], "AAPL")
        self.assertEqual(opps[0]['strike'], K)
        # Verify calculated IV is close to target
        self.assertAlmostEqual(opps[0]['iv'], target_iv, places=2)
        # Verify Delta is in range
        delta = opps[0]['delta']
        print(f"Test found Delta: {delta}")
        self.assertTrue(-0.40 <= delta <= -0.15)

    def test_scan_opportunities_low_iv(self):
        # Setup Mock Data with Low IV
        S = 100
        K = 98
        T = 7 / 365.0
        r = 0.05
        target_iv = 0.10 # Low IV, should be filtered out

        opt_price = black_scholes_price("put", S, K, T, r, target_iv)

        self.client.mock_prices["AAPL"] = S
        opt_key = f"AAPL_OPT_P_{K}"
        self.client.mock_prices[opt_key] = opt_price

        opps = self.strategy.scan_opportunities(["AAPL"])
        self.assertEqual(len(opps), 0)

    def test_execute_wheel_sell_put(self):
        # Initial state: no position
        opp = {"symbol": "AAPL", "strike": 100, "expiry": "20231215"}
        self.strategy.execute_wheel(opp)
        # Should place a SELL order (Put)
        self.assertEqual(len(self.client.orders), 1)
        contract, order = self.client.orders[0]
        self.assertEqual(contract.symbol, "AAPL")
        self.assertEqual(contract.right, "P")
        self.assertEqual(order.action, "SELL")

    def test_execute_wheel_covered_call(self):
        # Mock owning the stock
        stock_contract = type('obj', (object,), {'symbol': 'AAPL', 'secType': 'STK'})
        self.client.add_mock_position(stock_contract, 100, 150.0)

        opp = {"symbol": "AAPL", "strike": 100, "expiry": "20231215"}
        self.strategy.execute_wheel(opp)
        # Should place a SELL order (Call)
        self.assertEqual(len(self.client.orders), 1)
        contract, order = self.client.orders[0]
        self.assertEqual(contract.symbol, "AAPL")
        self.assertEqual(contract.right, "C")
        self.assertEqual(order.action, "SELL")

if __name__ == '__main__':
    unittest.main()
