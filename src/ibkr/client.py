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
        self.account_summary = {} # reqId -> {tag -> (value, currency)}
        self.account_summary_event = threading.Event()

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

    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        if reqId not in self.account_summary:
            self.account_summary[reqId] = {}
        if account not in self.account_summary[reqId]:
            self.account_summary[reqId][account] = {}
        self.account_summary[reqId][account][tag] = (value, currency)

    def accountSummaryEnd(self, reqId: int):
        self.account_summary_event.set()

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

    def place_order(self, contract: Contract, order: Order):
        if self.next_valid_order_id is None:
            print("Not connected")
            return
        self.placeOrder(self.next_valid_order_id, contract, order)
        self.next_valid_order_id += 1

    def get_account_summary(self, reqId: int = 9001, groupName: str = "All", tags: str = "$LEDGER:ALL"):
        self.account_summary_event.clear()
        if reqId in self.account_summary:
            del self.account_summary[reqId]

        try:
            self.reqAccountSummary(reqId, groupName, tags)
            # Wait for the summary to be populated
            if not self.account_summary_event.wait(timeout=5):
                print(f"Timeout waiting for account summary reqId {reqId}")
        finally:
            self.cancelAccountSummary(reqId)

        return self.account_summary.get(reqId, {})
