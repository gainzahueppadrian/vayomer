from ibapi.contract import Contract
from ibapi.order import Order

class MockIBClient:
    def __init__(self):
        self.connected = False
        self.orders = []
        self.positions = []
        self.market_data = {}

    def connect_and_run(self, host='127.0.0.1', port=7497, clientId=1):
        self.connected = True
        print("Mock IB Client Connected")

    def disconnect(self):
        self.connected = False
        print("Mock IB Client Disconnected")

    def get_market_price(self, contract: Contract, reqId: int):
        # Return a mock price
        print(f"Mock requesting market price for {contract.symbol}")
        # Simulate a callback or just store data that can be retrieved
        self.market_data[reqId] = 100.0 # Mock price

    def get_market_data_sync(self, contract: Contract, reqId: int, timeout=2.0):
        print(f"Mock requesting sync market data for {contract.symbol} (Type: {contract.secType})")
        if contract.secType == "OPT":
            return {
                'impliedVol': 0.25,
                'delta': -0.3,
                'optPrice': 2.5,
                'pvDividend': 0.0,
                'gamma': 0.05,
                'vega': 0.1,
                'theta': -0.05,
                'undPrice': 100.0
            }
        else:
            return {4: 100.0} # Last price

    def place_order(self, contract: Contract, order: Order):
        print(f"Mock placing order: {order.action} {order.totalQuantity} {contract.symbol} @ {order.lmtPrice}")
        self.orders.append((contract, order))

    def get_positions(self):
        return self.positions

    def add_mock_position(self, contract, position, avgCost):
        self.positions.append(("MockAccount", contract, position, avgCost))
