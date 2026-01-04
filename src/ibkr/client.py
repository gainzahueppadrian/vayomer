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

    def get_price_sync(self, contract: Contract, timeout=5):
        if self.next_valid_order_id is None:
             print("Not connected, cannot fetch price")
             return None

        reqId = self.next_valid_order_id
        self.next_valid_order_id += 1

        self.market_data[reqId] = {}

        self.get_market_price(contract, reqId)

        start_time = time.time()
        while time.time() - start_time < timeout:
            data = self.market_data.get(reqId, {})
            # Check for Last (4), Delayed Last (68), Bid (1), Delayed Bid (66)
            price = data.get(4) or data.get(68) or data.get(1) or data.get(66)
            if price and price > 0:
                return price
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
