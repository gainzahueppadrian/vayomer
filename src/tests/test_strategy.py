import unittest
from src.strategy.wheel import WheelStrategy
from src.ibkr.mock_client import MockIBClient

class TestStrategy(unittest.TestCase):
    def setUp(self):
        self.client = MockIBClient()
        self.strategy = WheelStrategy(self.client)

    def test_scan_opportunities(self):
        opps = self.strategy.scan_opportunities(["AAPL"])
        self.assertEqual(len(opps), 1)
        self.assertEqual(opps[0]['symbol'], "AAPL")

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
