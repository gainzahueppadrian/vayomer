from ibapi.contract import Contract
from ibapi.order import Order

class MockIBClient:
    def __init__(self):
        self.connected = False
        self.orders = []
        self.positions = []
        self.market_data = {}
        # Predefined mock data keyed by symbol
        self.mock_prices = {}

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

    def get_market_data_sync(self, contract: Contract, timeout=5):
        # Return pre-configured price or default
        # Check specific contract matches first (e.g. options)
        key = f"{contract.symbol}_{contract.secType}_{contract.right}_{contract.strike}" if contract.secType == "OPT" else contract.symbol

        if key in self.mock_prices:
            return self.mock_prices[key]

        # Fallback for stock if just symbol is in mock_prices
        if contract.symbol in self.mock_prices and contract.secType == "STK":
            return self.mock_prices[contract.symbol]

        return 100.0 # Default mock price

    def place_order(self, contract: Contract, order: Order):
        print(f"Mock placing order: {order.action} {order.totalQuantity} {contract.symbol} @ {order.lmtPrice}")
        self.orders.append((contract, order))

    def get_positions(self):
        return self.positions

    def add_mock_position(self, contract, position, avgCost):
        self.positions.append(("MockAccount", contract, position, avgCost))
