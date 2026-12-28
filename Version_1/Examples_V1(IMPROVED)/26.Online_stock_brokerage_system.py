from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional, Protocol


# ============================================================
# 1. Enums and exceptions
# ============================================================

class OrderType(Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class Side(Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(Enum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"


class InsufficientFundsError(Exception):
    pass


class InsufficientStockError(Exception):
    pass


# ============================================================
# 2. Trade and account
# ============================================================

@dataclass(frozen=True)
class Trade:
    trade_id: str
    symbol: str
    side: Side
    quantity: int
    price: Decimal
    timestamp: datetime

    @property
    def total(self) -> Decimal:
        return self.price * self.quantity


class Account:
    """Tracks cash, holdings and resources reserved by open orders."""

    def __init__(self, initial_cash: Decimal):
        if initial_cash < 0:
            raise ValueError("Initial cash cannot be negative.")

        self._cash = initial_cash
        self._reserved_cash = Decimal("0")
        self._holdings: Dict[str, int] = {}
        self._reserved_stocks: Dict[str, int] = {}
        self._trades: List[Trade] = []
        self._lock = threading.RLock()

    def reserve_cash(self, amount: Decimal) -> None:
        if amount <= 0:
            raise ValueError("Reservation must be positive.")
        with self._lock:
            available = self._cash - self._reserved_cash
            if available < amount:
                raise InsufficientFundsError("Insufficient available cash.")
            self._reserved_cash += amount

    def release_cash(self, amount: Decimal) -> None:
        with self._lock:
            self._reserved_cash -= amount
            if self._reserved_cash < 0:
                raise ValueError("Cash reservation underflow.")

    def reserve_stock(self, symbol: str, quantity: int) -> None:
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        with self._lock:
            available = self._holdings.get(symbol, 0) - self._reserved_stocks.get(symbol, 0)
            if available < quantity:
                raise InsufficientStockError(f"Insufficient available {symbol} shares.")
            self._reserved_stocks[symbol] = self._reserved_stocks.get(symbol, 0) + quantity

    def release_stock(self, symbol: str, quantity: int) -> None:
        with self._lock:
            remaining = self._reserved_stocks.get(symbol, 0) - quantity
            if remaining < 0:
                raise ValueError("Stock reservation underflow.")
            if remaining == 0:
                self._reserved_stocks.pop(symbol, None)
            else:
                self._reserved_stocks[symbol] = remaining

    def add_initial_stock(self, symbol: str, quantity: int) -> None:
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        with self._lock:
            self._holdings[symbol] = self._holdings.get(symbol, 0) + quantity

    @staticmethod
    def settle_trade(buyer: Account, seller: Account, symbol: str,
                     quantity: int, price: Decimal, reserved_unit_price: Decimal, trade_id: str) -> None:
        """Apply both sides under deterministic lock ordering."""
        total = price * quantity
        first, second = sorted((buyer, seller), key=id)

        with first._lock:
            with second._lock:
                if buyer._reserved_cash < reserved_unit_price * quantity:
                    raise InsufficientFundsError("Reserved cash is insufficient at execution price.")

                if seller._reserved_stocks.get(symbol, 0) < quantity:
                    raise InsufficientStockError("Reserved shares are insufficient.")

                buyer._reserved_cash -= reserved_unit_price * quantity
                buyer._cash -= total
                seller._reserved_stocks[symbol] -= quantity
                seller._holdings[symbol] -= quantity

                if seller._reserved_stocks[symbol] == 0:
                    seller._reserved_stocks.pop(symbol)
                if seller._holdings[symbol] == 0:
                    seller._holdings.pop(symbol)

                buyer._holdings[symbol] = buyer._holdings.get(symbol, 0) + quantity
                seller._cash += total

                now = datetime.now(timezone.utc)
                buyer._trades.append(Trade(trade_id, symbol, Side.BUY, quantity, price, now))
                seller._trades.append(Trade(trade_id, symbol, Side.SELL, quantity, price, now))

    def get_cash_balance(self) -> Decimal:
        with self._lock:
            return self._cash

    def get_available_cash(self) -> Decimal:
        with self._lock:
            return self._cash - self._reserved_cash

    def get_holdings(self) -> Dict[str, int]:
        with self._lock:
            return dict(self._holdings)

    def get_available_stock(self, symbol: str) -> int:
        with self._lock:
            return self._holdings.get(symbol, 0) - self._reserved_stocks.get(symbol, 0)

    def get_trades(self) -> List[Trade]:
        with self._lock:
            return list(self._trades)


# ============================================================
# 3. Stock and price observer
# ============================================================

class StockObserver(Protocol):
    def update(self, stock: "Stock") -> None: ...


class Stock:
    def __init__(self, symbol: str, price: Decimal):
        if not symbol or price <= 0:
            raise ValueError("Stock symbol and positive price are required.")
        self.symbol = symbol
        self._price = price
        self._observers: List[StockObserver] = []
        self._lock = threading.Lock()

    @property
    def price(self) -> Decimal:
        with self._lock:
            return self._price

    def add_observer(self, observer: StockObserver) -> None:
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def remove_observer(self, observer: StockObserver) -> None:
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def update_price(self, new_price: Decimal) -> None:
        if new_price <= 0:
            raise ValueError("Stock price must be positive.")

        with self._lock:
            if new_price == self._price:
                return
            self._price = new_price
            observers = list(self._observers)

        # Notify outside the lock.
        for observer in observers:
            observer.update(self)


# ============================================================
# 4. User
# ============================================================

class User:
    def __init__(self, name: str, initial_cash: Decimal):
        self.user_id = uuid.uuid4().hex[:8].upper()
        self.name = name
        self.account = Account(initial_cash)

    def update(self, stock: Stock) -> None:
        print(f"[Price alert] {self.name}: {stock.symbol} is now {stock.price}")


# ============================================================
# 5. Order
# ============================================================

class Order:
    def __init__(self, user: User, stock: Stock, side: Side,
                 order_type: OrderType, quantity: int,
                 limit_price: Optional[Decimal] = None):
        if quantity <= 0:
            raise ValueError("Order quantity must be positive.")
        if order_type == OrderType.LIMIT and (limit_price is None or limit_price <= 0):
            raise ValueError("Limit orders need a positive limit price.")
        if order_type == OrderType.MARKET and limit_price is not None:
            raise ValueError("Market orders must not have a limit price.")

        self.order_id = uuid.uuid4().hex[:8].upper()
        self.user = user
        self.stock = stock
        self.side = side
        self.order_type = order_type
        self.quantity = quantity
        self.limit_price = limit_price
        self.filled_quantity = 0
        self.status = OrderStatus.OPEN
        self.sequence = 0
        self.reservation_price: Optional[Decimal] = None

    @property
    def remaining_quantity(self) -> int:
        return self.quantity - self.filled_quantity

    @property
    def is_active(self) -> bool:
        return self.status in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED)

    def can_execute_at(self, price: Decimal) -> bool:
        if self.order_type == OrderType.MARKET:
            return True
        if self.side == Side.BUY:
            return price <= self.limit_price
        return price >= self.limit_price

    def mark_filled(self, quantity: int) -> None:
        if not self.is_active or quantity <= 0 or quantity > self.remaining_quantity:
            raise ValueError("Invalid fill.")
        self.filled_quantity += quantity
        self.status = (OrderStatus.FILLED if self.remaining_quantity == 0
                       else OrderStatus.PARTIALLY_FILLED)

    def cancel(self) -> None:
        if not self.is_active:
            raise ValueError("Only active orders can be cancelled.")
        self.status = OrderStatus.CANCELLED


# ============================================================
# 6. Stock exchange and matching engine
# ============================================================

class StockExchange:
    def __init__(self):
        self._buy_book: Dict[str, List[Order]] = {}
        self._sell_book: Dict[str, List[Order]] = {}
        self._sequence = 0
        self._lock = threading.RLock()

    def place_order(self, order: Order) -> None:
        with self._lock:
            self._sequence += 1
            order.sequence = self._sequence

            symbol = order.stock.symbol
            if order.side == Side.BUY:
                self._buy_book.setdefault(symbol, []).append(order)
            else:
                self._sell_book.setdefault(symbol, []).append(order)

            self._match(symbol)

            # Market orders are immediate-or-cancel: any remainder is cancelled.
            if order.order_type == OrderType.MARKET and order.is_active:
                self._cancel_locked(order)

            self._remove_inactive(symbol)

    def cancel_order(self, order: Order, requesting_user: User) -> None:
        with self._lock:
            if order.user is not requesting_user:
                raise PermissionError("Cannot cancel another user's order.")
            if not order.is_active:
                raise ValueError("Order is no longer active.")
            self._cancel_locked(order)
            self._remove_inactive(order.stock.symbol)

    def _cancel_locked(self, order: Order) -> None:
        remaining = order.remaining_quantity
        account = order.user.account

        if order.side == Side.BUY:
            account.release_cash(order.reservation_price * remaining)
        else:
            account.release_stock(order.stock.symbol, remaining)

        order.cancel()

    def _match(self, symbol: str) -> None:
        while True:
            buy = self._best_order(self._buy_book.get(symbol, []), Side.BUY)
            sell = self._best_order(self._sell_book.get(symbol, []), Side.SELL)

            if buy is None or sell is None:
                return

            price = self._execution_price(buy, sell)
            if not buy.can_execute_at(price) or not sell.can_execute_at(price):
                return

            quantity = min(buy.remaining_quantity, sell.remaining_quantity)
            trade_id = uuid.uuid4().hex[:10].upper()

            try:
                Account.settle_trade(
                    buy.user.account, sell.user.account,
                    symbol, quantity, price, buy.reservation_price, trade_id
                )
            except InsufficientFundsError:
                self._cancel_locked(buy)
                continue
            except InsufficientStockError:
                self._cancel_locked(sell)
                continue

            buy.mark_filled(quantity)
            sell.mark_filled(quantity)

            buy.stock.update_price(price)

        # Unreachable; loop exits through return.

    @staticmethod
    def _best_order(orders: List[Order], side: Side) -> Optional[Order]:
        active = [order for order in orders if order.is_active]
        if not active:
            return None

        if side == Side.BUY:
            # Higher limit price first; market orders have highest priority.
            return min(active, key=lambda o: (
                0 if o.order_type == OrderType.MARKET else 1,
                -(o.limit_price or Decimal("0")),
                o.sequence
            ))

        return min(active, key=lambda o: (
            0 if o.order_type == OrderType.MARKET else 1,
            o.limit_price or Decimal("0"),
            o.sequence
        ))

    @staticmethod
    def _execution_price(buy: Order, sell: Order) -> Decimal:
        # The older/resting order sets the execution price.
        resting = buy if buy.sequence < sell.sequence else sell
        if resting.order_type == OrderType.LIMIT:
            return resting.limit_price
        # If the resting order is market, use the incoming limit price if present;
        # otherwise use the current quote.
        incoming = sell if resting is buy else buy
        return incoming.limit_price or incoming.stock.price

    def _remove_inactive(self, symbol: str) -> None:
        for book in (self._buy_book, self._sell_book):
            if symbol in book:
                book[symbol] = [order for order in book[symbol] if order.is_active]


# ============================================================
# 7. Brokerage facade
# ============================================================

class StockBrokerageSystem:
    """Facade for users, stocks, order placement and account queries."""

    def __init__(self):
        self._users: Dict[str, User] = {}
        self._stocks: Dict[str, Stock] = {}
        self._orders: Dict[str, Order] = {}
        self._exchange = StockExchange()
        self._lock = threading.Lock()

    def register_user(self, name: str, initial_cash: Decimal) -> User:
        user = User(name, initial_cash)
        with self._lock:
            self._users[user.user_id] = user
        return user

    def add_stock(self, symbol: str, price: Decimal) -> Stock:
        with self._lock:
            if symbol in self._stocks:
                raise ValueError("Stock already exists.")
            stock = Stock(symbol, price)
            self._stocks[symbol] = stock
            return stock

    def get_stock(self, symbol: str) -> Stock:
        with self._lock:
            if symbol not in self._stocks:
                raise ValueError(f"Unknown stock: {symbol}")
            return self._stocks[symbol]

    def place_order(self, order: Order) -> None:
        account = order.user.account
        remaining = order.quantity

        if order.side == Side.BUY:
            reference_price = (order.limit_price if order.order_type == OrderType.LIMIT
                               else order.stock.price)
            order.reservation_price = reference_price
            account.reserve_cash(reference_price * remaining)
        else:
            account.reserve_stock(order.stock.symbol, remaining)

        try:
            self._exchange.place_order(order)
            with self._lock:
                self._orders[order.order_id] = order
        except Exception:
            # If exchange placement fails before normal order cleanup, release reserve.
            if order.is_active:
                if order.side == Side.BUY:
                    reference_price = (order.limit_price if order.order_type == OrderType.LIMIT
                                       else order.stock.price)
                    account.release_cash(reference_price * order.remaining_quantity)
                else:
                    account.release_stock(order.stock.symbol, order.remaining_quantity)
            raise

    def cancel_order(self, user: User, order_id: str) -> None:
        with self._lock:
            order = self._orders.get(order_id)
        if order is None:
            raise ValueError("Unknown order.")
        self._exchange.cancel_order(order, user)

    def get_portfolio(self, user: User) -> Dict[str, int]:
        return user.account.get_holdings()

    def get_transaction_history(self, user: User) -> List[Trade]:
        return user.account.get_trades()


# ============================================================
# 8. Demo
# ============================================================

def main() -> None:
    broker = StockBrokerageSystem()

    apple = broker.add_stock("AAPL", Decimal("150.00"))
    alice = broker.register_user("Alice", Decimal("20000.00"))
    bob = broker.register_user("Bob", Decimal("25000.00"))
    bob.account.add_initial_stock("AAPL", 50)

    apple.add_observer(alice)
    apple.add_observer(bob)

    # Alice places a limit buy; it rests until a matching sell arrives.
    buy = Order(alice, apple, Side.BUY, OrderType.LIMIT, 10, Decimal("151.00"))
    broker.place_order(buy)

    # Bob's sell order matches Alice's buy order.
    sell = Order(bob, apple, Side.SELL, OrderType.LIMIT, 6, Decimal("150.50"))
    broker.place_order(sell)

    print("Buy order:", buy.status.value, buy.filled_quantity, "/", buy.quantity)
    print("Sell order:", sell.status.value, sell.filled_quantity, "/", sell.quantity)
    print("Alice cash:", alice.account.get_cash_balance())
    print("Alice portfolio:", broker.get_portfolio(alice))
    print("Bob portfolio:", broker.get_portfolio(bob))

    # Cancel the remaining open portion of Alice's order.
    broker.cancel_order(alice, buy.order_id)
    print("Buy order after cancellation:", buy.status.value)
    print("Alice available cash:", alice.account.get_available_cash())

    print("Alice trades:", broker.get_transaction_history(alice))
    print("Bob trades:", broker.get_transaction_history(bob))


if __name__ == "__main__":
    main()