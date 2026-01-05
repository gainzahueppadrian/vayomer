import unittest
from src.ibkr.client import IBClient
from ibapi.ticktype import TickTypeEnum

class TestIBClientTicks(unittest.TestCase):
    def test_tick_handling(self):
        client = IBClient()
        req_id = 1

        # Test tickPrice
        # tickType 1 = BID, 2 = ASK
        client.tickPrice(req_id, 1, 100.50, None)
        client.tickPrice(req_id, 2, 101.00, None)

        # Test tickSize
        # tickType 0 = BID_SIZE, 3 = ASK_SIZE
        client.tickSize(req_id, 0, 10)
        client.tickSize(req_id, 3, 20)

        # Test tickString
        # tickType 45 = LAST_TIMESTAMP
        client.tickString(req_id, 45, "123456789")

        # Test tickGeneric
        # tickType 49 = HALTED
        client.tickGeneric(req_id, 49, 0.0)

        # Test tickOptionComputation
        # tickType 13 = MODEL_OPTION
        client.tickOptionComputation(req_id, 13, 0.2, 0.5, 1.2, 0.0, 0.1, 0.05, -0.01, 100.0)

        # Verify stored data
        data = client.market_data[req_id]

        self.assertEqual(data[1], 100.50)
        self.assertEqual(data[2], 101.00)
        self.assertEqual(data[0], 10)
        self.assertEqual(data[3], 20)
        self.assertEqual(data[45], "123456789")
        self.assertEqual(data[49], 0.0)

        opt_data = data[13]
        self.assertIsInstance(opt_data, dict)
        self.assertEqual(opt_data["impliedVol"], 0.2)
        self.assertEqual(opt_data["delta"], 0.5)
        self.assertEqual(opt_data["undPrice"], 100.0)
