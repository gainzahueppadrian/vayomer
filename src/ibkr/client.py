import threading
import time
import queue
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.common import TickerId, BarData

class IBClient(EWrapper, EClient):
    def __init__(self):
        EClient.__init__(self, self)
        self.next_valid_order_id = None
        self.connected_event = threading.Event()

        # Data queues and events for synchronous calls
        self._historical_data_queue = {} # reqId -> list of bars
        self._historical_data_events = {} # reqId -> threading.Event

        self._sec_def_opt_params_queue = {} # reqId -> list of params
        self._sec_def_opt_params_events = {} # reqId -> threading.Event

        self.market_data = {} # reqId -> price
        self.market_data_events = {} # reqId -> threading.Event

        self.positions = [] # list of (account, contract, pos, avgCost)
        self.position_event = threading.Event()

    def error(self, reqId: TickerId, errorCode: int, errorString: str, advancedOrderRejectJson = ""):
        print(f"Error: {reqId}, {errorCode}, {errorString}")

    def nextValidId(self, orderId: int):
        super().nextValidId(orderId)
        self.next_valid_order_id = orderId
        self.connected_event.set()
        print(f"Connected. Next Valid Id: {self.next_valid_order_id}")

    # Historical Data Wrappers
    def historicalData(self, reqId: int, bar: BarData):
        if reqId not in self._historical_data_queue:
            self._historical_data_queue[reqId] = []
        self._historical_data_queue[reqId].append(bar)

    def historicalDataEnd(self, reqId: int, start: str, end: str):
        if reqId in self._historical_data_events:
            self._historical_data_events[reqId].set()

    # Security Definition Option Parameter Wrappers
    def securityDefinitionOptionParameter(self, reqId: int, exchange: str, underlyingConId: int, tradingClass: str, multiplier: str, expirations: set, strikes: set):
        if reqId not in self._sec_def_opt_params_queue:
            self._sec_def_opt_params_queue[reqId] = []
        self._sec_def_opt_params_queue[reqId].append({
            "exchange": exchange,
            "underlyingConId": underlyingConId,
            "tradingClass": tradingClass,
            "multiplier": multiplier,
            "expirations": sorted(list(expirations)),
            "strikes": sorted(list(strikes))
        })

    def securityDefinitionOptionParameterEnd(self, reqId: int):
        if reqId in self._sec_def_opt_params_events:
            self._sec_def_opt_params_events[reqId].set()

    def tickPrice(self, reqId: TickerId, tickType: int, price: float, attrib):
        # tickType 4 is Last, 9 is Close.
        if reqId not in self.market_data:
            self.market_data[reqId] = {}
        self.market_data[reqId][tickType] = price

        # Only signal if we have a useful price (Last or Close)
        if reqId in self.market_data_events:
            if tickType == 4 or tickType == 9:
                self.market_data_events[reqId].set()
            # If we don't get Last/Close, the sync method will timeout and fall back to whatever we have.

    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        self.positions.append((account, contract, position, avgCost))

    def positionEnd(self):
        self.position_event.set()
        print("Position download finished")

    def connect_and_run(self, host='127.0.0.1', port=7497, clientId=1):
        self.connect(host, port, clientId)
        thread = threading.Thread(target=self.run)
        thread.start()
        self.connected_event.wait()

    def get_historical_data_sync(self, reqId: int, contract: Contract, endDateTime: str, durationStr: str, barSizeSetting: str, whatToShow: str, useRTH: int, formatDate: int):
        """
        Synchronous wrapper for reqHistoricalData
        """
        self._historical_data_queue[reqId] = []
        self._historical_data_events[reqId] = threading.Event()

        self.reqHistoricalData(reqId, contract, endDateTime, durationStr, barSizeSetting, whatToShow, useRTH, formatDate, False, [])

        # Wait for data (timeout 10s)
        self._historical_data_events[reqId].wait(timeout=10)
        return self._historical_data_queue[reqId]

    def get_sec_def_opt_params_sync(self, reqId: int, underlyingSymbol: str, futFopExchange: str, underlyingSecType: str, underlyingConId: int):
        """
        Synchronous wrapper for reqSecDefOptParams
        """
        self._sec_def_opt_params_queue[reqId] = []
        self._sec_def_opt_params_events[reqId] = threading.Event()

        self.reqSecDefOptParams(reqId, underlyingSymbol, futFopExchange, underlyingSecType, underlyingConId)

        self._sec_def_opt_params_events[reqId].wait(timeout=10)
        return self._sec_def_opt_params_queue.get(reqId, [])

    def get_market_price_sync(self, reqId: int, contract: Contract):
        """
        Synchronous wrapper to get current market price (LAST or CLOSE).
        """
        self.market_data_events[reqId] = threading.Event()
        self.reqMarketDataType(3) # Delayed Frozen if necessary, or 1 for live
        self.reqMktData(reqId, contract, "", False, False, [])

        # Wait for meaningful data (Last/Close)
        got_data = self.market_data_events[reqId].wait(timeout=5)

        ticks = self.market_data.get(reqId, {})
        price = ticks.get(4) # Last
        if price is None:
            price = ticks.get(9) # Close
        if price is None:
             # fallback to any available if we timed out but got something else (e.g. Bid/Ask midpoint?)
             # For now, just return None or first available if desperate
             if ticks:
                 price = list(ticks.values())[0]

        self.cancelMktData(reqId)
        return price

    def refresh_positions(self):
        self.positions = []
        self.position_event.clear()
        self.reqPositions()
        self.position_event.wait(timeout=5)
        return self.positions

    def place_order(self, contract: Contract, order: Order):
        if self.next_valid_order_id is None:
            print("Not connected")
            return
        self.placeOrder(self.next_valid_order_id, contract, order)
        self.next_valid_order_id += 1

    def get_account_summary(self):
        # Simplified
        pass
