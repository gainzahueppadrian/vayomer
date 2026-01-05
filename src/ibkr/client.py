import threading
import time
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.common import TickerId

class IBClient(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.next_valid_order_id = None
        self.connected_event = threading.Event()
        self.contract_details_queue = {} # reqId -> list of details
        self.market_data = {} # reqId -> price
        self.option_greeks = {} # reqId -> {impliedVol, delta, ...}
        self.positions = [] # list of (account, contract, pos, avgCost)

    def error(self, reqId: TickerId, errorCode: int, errorString: str, advancedOrderRejectJson = ""):
        print(f"Error: {reqId}, {errorCode}, {errorString}")

    def nextValidId(self, orderId: int):
        super().nextValidId(orderId)
        self.next_valid_order_id = orderId
        self.connected_event.set()
        print(f"Connected. Next Valid Id: {self.next_valid_order_id}")

    def contractDetails(self, reqId: int, contractDetails):
        if reqId not in self.contract_details_queue:
            self.contract_details_queue[reqId] = []
        self.contract_details_queue[reqId].append(contractDetails)

    def contractDetailsEnd(self, reqId: int):
        # Signal that details are done for this reqId if needed
        pass

    def tickPrice(self, reqId: TickerId, tickType: int, price: float, attrib):
        # tickType 4 is Last, 1 is Bid, 2 is Ask. Simplification for now.
        if reqId not in self.market_data:
            self.market_data[reqId] = {}
        self.market_data[reqId][tickType] = price

    def tickOptionComputation(self, reqId: TickerId, tickType: int, impliedVol: float, delta: float, optPrice: float, pvDividend: float, gamma: float, vega: float, theta: float, undPrice: float):
        if reqId not in self.option_greeks:
            self.option_greeks[reqId] = {}
        self.option_greeks[reqId] = {
            'impliedVol': impliedVol,
            'delta': delta,
            'optPrice': optPrice,
            'pvDividend': pvDividend,
            'gamma': gamma,
            'vega': vega,
            'theta': theta,
            'undPrice': undPrice
        }

    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        self.positions.append((account, contract, position, avgCost))

    def positionEnd(self):
        print("Position download finished")

    def connect_and_run(self, host='127.0.0.1', port=7497, clientId=1):
        self.connect(host, port, clientId)
        thread = threading.Thread(target=self.run)
        thread.start()
        self.connected_event.wait()

    def get_market_price(self, contract: Contract, reqId: int):
        self.reqMarketDataType(3) # Delayed frozen
        self.reqMktData(reqId, contract, "", False, False, [])
        # In a real app, we'd wait for the callback or use a queue/event.
        # This is a non-blocking request.

    def get_market_data_sync(self, contract: Contract, reqId: int, timeout=2.0):
        """
        Synchronously wait for market data (price or greeks).
        Returns the data dictionary or None if timeout.
        """
        self.reqMarketDataType(3) # Delayed frozen
        self.reqMktData(reqId, contract, "", False, False, [])

        start_time = time.time()
        while time.time() - start_time < timeout:
            if contract.secType == "OPT":
                if reqId in self.option_greeks:
                     return self.option_greeks[reqId]
            else:
                if reqId in self.market_data:
                     return self.market_data[reqId]
            time.sleep(0.1)
        return None

    def place_order(self, contract: Contract, order: Order):
        if self.next_valid_order_id is None:
            print("Not connected")
            return
        self.placeOrder(self.next_valid_order_id, contract, order)
        self.next_valid_order_id += 1

    def get_account_summary(self):
        # Simplified
        pass
