
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Dict, List, Optional


# ============================================================
# 1. ENUMS AND HELPERS
# ============================================================

class TableStatus(Enum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    OCCUPIED = "OCCUPIED"


class ReservationStatus(Enum):
    CONFIRMED = "CONFIRMED"
    SEATED = "SEATED"
    CANCELLED = "CANCELLED"


class ItemStatus(Enum):
    ORDERED = "ORDERED"
    PREPARING = "PREPARING"
    READY = "READY"
    SERVED = "SERVED"


class OrderStatus(Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    READY = "READY"
    SERVED = "SERVED"


class PaymentStatus(Enum):
    UNPAID = "UNPAID"
    PROCESSING = "PROCESSING"
    PAID = "PAID"


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


# ============================================================
# 2. TABLE
# ============================================================

class Table:

    def __init__(self, table_id: int, capacity: int):
        if capacity <= 0:
            raise ValueError("Capacity must be positive")

        self.id = table_id
        self.capacity = capacity
        self._status = TableStatus.AVAILABLE
        self._lock = threading.Lock()

    @property
    def status(self):
        with self._lock:
            return self._status

    def try_transition(self, expected, new_status):
        """Atomic state transition to prevent double booking."""

        with self._lock:
            if self._status != expected:
                return False

            self._status = new_status
            return True


# ============================================================
# 3. RESERVATION
# ============================================================

class Reservation:

    def __init__(
        self,
        reservation_id: int,
        table: Table,
        customer: str,
        party_size: int
    ):
        self.id = reservation_id
        self.table = table
        self.customer = customer
        self.party_size = party_size
        self.status = ReservationStatus.CONFIRMED


# ============================================================
# 4. MENU
# ============================================================

class MenuItem:

    def __init__(self, item_id: str, name: str, price):
        self.id = item_id
        self.name = name
        self.price = money(price)


class Menu:

    def __init__(self):
        self._items: Dict[str, MenuItem] = {}

    def add_item(self, item: MenuItem):
        if item.id in self._items:
            raise ValueError("Menu item already exists")

        self._items[item.id] = item

    def get_item(self, item_id: str) -> MenuItem:
        item = self._items.get(item_id)

        if item is None:
            raise ValueError(f"Unknown menu item: {item_id}")

        return item

    def all_items(self):
        return list(self._items.values())


# ============================================================
# 5. ORDER OBSERVER
# ============================================================

class OrderObserver(ABC):

    @abstractmethod
    def update(self, item: "OrderItem"):
        pass


# ============================================================
# 6. ORDER ITEM
# ============================================================

class OrderItem:

    TRANSITIONS = {
        ItemStatus.ORDERED: ItemStatus.PREPARING,
        ItemStatus.PREPARING: ItemStatus.READY,
        ItemStatus.READY: ItemStatus.SERVED
    }

    def __init__(
        self,
        menu_item: MenuItem,
        quantity: int,
        order_id: int,
        table_id: int
    ):
        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        self.menu_item = menu_item
        self.quantity = quantity
        self.order_id = order_id
        self.table_id = table_id

        self._status = ItemStatus.ORDERED
        self._observers: List[OrderObserver] = []
        self._lock = threading.Lock()

    @property
    def status(self):
        with self._lock:
            return self._status

    @property
    def line_total(self):
        return self.menu_item.price * self.quantity

    def add_observer(self, observer: OrderObserver):
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def advance_if(self, expected: ItemStatus) -> bool:
        """Atomic transition. Notify observers outside the lock."""

        with self._lock:

            if self._status != expected:
                return False

            new_status = self.TRANSITIONS.get(expected)

            if new_status is None:
                raise ValueError("Item already served")

            self._status = new_status

            observers = (
                list(self._observers)
                if new_status == ItemStatus.READY
                else []
            )

        for observer in observers:
            observer.update(self)

        return True


# ============================================================
# 7. ORDER
# ============================================================

class Order:

    def __init__(
        self,
        order_id: int,
        table_id: int,
        waiter: "Waiter",
        chef: "Chef"
    ):
        self.id = order_id
        self.table_id = table_id
        self.waiter = waiter
        self.chef = chef

        self.items: List[OrderItem] = []

        self._payment_status = PaymentStatus.UNPAID
        self._lock = threading.Lock()

    def add_item(self, item: OrderItem):
        self.items.append(item)

    @property
    def subtotal(self):
        return sum(
            (item.line_total for item in self.items),
            Decimal("0.00")
        )

    @property
    def status(self):

        statuses = {item.status for item in self.items}

        if statuses == {ItemStatus.SERVED}:
            return OrderStatus.SERVED

        if statuses <= {ItemStatus.READY, ItemStatus.SERVED}:
            return OrderStatus.READY

        if statuses == {ItemStatus.ORDERED}:
            return OrderStatus.PENDING

        return OrderStatus.IN_PROGRESS

    @property
    def payment_status(self):
        with self._lock:
            return self._payment_status

    def serve_all(self):
        """Serve only when every item is READY."""

        with self._lock:

            blocked = [
                item.menu_item.name
                for item in self.items
                if item.status != ItemStatus.READY
            ]

            if blocked:
                raise ValueError(
                    f"Items not ready: {', '.join(blocked)}"
                )

            for item in self.items:
                item.advance_if(ItemStatus.READY)

    def begin_payment(self):

        with self._lock:

            if self._payment_status != PaymentStatus.UNPAID:
                return False

            self._payment_status = PaymentStatus.PROCESSING
            return True

    def finish_payment(self, success: bool):

        with self._lock:

            if self._payment_status != PaymentStatus.PROCESSING:
                raise RuntimeError("Payment is not in progress")

            self._payment_status = (
                PaymentStatus.PAID
                if success
                else PaymentStatus.UNPAID
            )


# ============================================================
# 8. STAFF
# ============================================================

class Staff(ABC):

    def __init__(self, staff_id: str, name: str):
        self.id = staff_id
        self.name = name


# ============================================================
# 9. CHEF
# ============================================================

class Chef(Staff):

    def prepare_order(self, order: Order):

        if order.chef is not self:
            raise PermissionError("Chef is not assigned to this order")

        for item in order.items:
            item.advance_if(ItemStatus.ORDERED)

        print(f"[Chef {self.name}] Preparing order #{order.id}")

    def mark_ready(self, order: Order):

        if order.chef is not self:
            raise PermissionError("Chef is not assigned to this order")

        for item in order.items:
            item.advance_if(ItemStatus.PREPARING)


# ============================================================
# 10. WAITER
# ============================================================

class Waiter(Staff, OrderObserver):

    def __init__(self, staff_id: str, name: str):
        super().__init__(staff_id, name)

        self.notifications = []
        self._lock = threading.Lock()

    def update(self, item: OrderItem):

        message = (
            f"{item.quantity}x {item.menu_item.name} ready "
            f"for table {item.table_id}"
        )

        with self._lock:
            self.notifications.append(message)

        print(f"[Waiter {self.name}] {message}")

    def serve_order(self, order: Order):

        if order.waiter is not self:
            raise PermissionError("Waiter does not own this order")

        order.serve_all()

        print(f"[Waiter {self.name}] Served order #{order.id}")


# ============================================================
# 11. PAYMENT STRATEGY
# ============================================================

class PaymentStrategy(ABC):

    @abstractmethod
    def pay(self, amount: Decimal) -> bool:
        pass


class CashPayment(PaymentStrategy):

    def __init__(self, tendered):
        self.tendered = money(tendered)

    def pay(self, amount: Decimal) -> bool:

        if self.tendered < amount:
            print("[Cash] Insufficient amount")
            return False

        print(
            f"[Cash] Paid {amount}, "
            f"change {self.tendered - amount}"
        )

        return True


class CardPayment(PaymentStrategy):

    def __init__(self, card_number: str):
        self.card_number = card_number

    def pay(self, amount: Decimal) -> bool:

        if not (
            self.card_number.isdigit()
            and len(self.card_number) == 16
        ):
            print("[Card] Invalid card")
            return False

        print(f"[Card] Charged {amount}")
        return True


class MobilePayment(PaymentStrategy):

    def __init__(self, phone: str):
        self.phone = phone

    def pay(self, amount: Decimal) -> bool:

        print(f"[Mobile] Charged {amount} to {self.phone}")
        return True


# ============================================================
# 12. BILL
# ============================================================

class Bill:

    def __init__(
        self,
        order_id: int,
        subtotal: Decimal,
        tax: Decimal,
        service_charge: Decimal
    ):
        self.order_id = order_id
        self.subtotal = subtotal
        self.tax = tax
        self.service_charge = service_charge

        self.total = subtotal + tax + service_charge

    def print_bill(self):

        print(f"\n----- BILL #{self.order_id} -----")
        print(f"Subtotal       : {self.subtotal}")
        print(f"Tax            : {self.tax}")
        print(f"Service charge : {self.service_charge}")
        print(f"TOTAL          : {self.total}")


# ============================================================
# 13. BILL CALCULATOR
# ============================================================

class BillCalculator:

    def __init__(self, tax_rate="0.08", service_charge="5.00"):
        self.tax_rate = Decimal(tax_rate)
        self.service_charge = money(service_charge)

    def calculate(self, order: Order) -> Bill:

        subtotal = order.subtotal
        tax = money(subtotal * self.tax_rate)

        return Bill(
            order_id=order.id,
            subtotal=subtotal,
            tax=tax,
            service_charge=self.service_charge
        )


# ============================================================
# 14. RESTAURANT MANAGEMENT SYSTEM (FACADE)
# ============================================================

class RestaurantManagementSystem:

    def __init__(self):

        self._lock = threading.Lock()

        self._menu = Menu()

        self._tables: Dict[int, Table] = {}
        self._reservations: Dict[int, Reservation] = {}
        self._orders: Dict[int, Order] = {}

        self._chefs: List[Chef] = []
        self._waiters: Dict[str, Waiter] = {}

        self._next_order_id = 1
        self._next_reservation_id = 1
        self._next_chef = 0

        self._bill_calculator = BillCalculator()

    # --------------------------------------------------------
    # Setup
    # --------------------------------------------------------

    def add_table(self, table_id: int, capacity: int):

        with self._lock:

            if table_id in self._tables:
                raise ValueError("Table already exists")

            table = Table(table_id, capacity)
            self._tables[table_id] = table

            return table

    def add_chef(self, chef_id: str, name: str):

        with self._lock:

            if any(c.id == chef_id for c in self._chefs):
                raise ValueError("Chef already exists")

            chef = Chef(chef_id, name)
            self._chefs.append(chef)

            return chef

    def add_waiter(self, waiter_id: str, name: str):

        with self._lock:

            if waiter_id in self._waiters:
                raise ValueError("Waiter already exists")

            waiter = Waiter(waiter_id, name)
            self._waiters[waiter_id] = waiter

            return waiter

    def add_menu_item(self, item_id: str, name: str, price):

        with self._lock:

            item = MenuItem(item_id, name, price)
            self._menu.add_item(item)

            return item

    def view_menu(self):

        with self._lock:
            return self._menu.all_items()

    # --------------------------------------------------------
    # Reservations
    # --------------------------------------------------------

    def reserve_table(self, customer: str, party_size: int):

        if party_size <= 0:
            raise ValueError("Party size must be positive")

        with self._lock:

            candidates = sorted(
                (
                    t for t in self._tables.values()
                    if t.capacity >= party_size
                ),
                key=lambda t: (t.capacity, t.id)
            )

        for table in candidates:

            if table.try_transition(
                TableStatus.AVAILABLE,
                TableStatus.RESERVED
            ):

                with self._lock:

                    rid = self._next_reservation_id
                    self._next_reservation_id += 1

                    reservation = Reservation(
                        rid, table, customer, party_size
                    )

                    self._reservations[rid] = reservation

                    return reservation

        raise RuntimeError("No suitable table available")

    def seat_reservation(self, reservation_id: int):

        with self._lock:

            reservation = self._get(
                self._reservations, reservation_id, "reservation"
            )

            if reservation.status != ReservationStatus.CONFIRMED:
                raise ValueError("Reservation cannot be seated")

            if not reservation.table.try_transition(
                TableStatus.RESERVED,
                TableStatus.OCCUPIED
            ):
                raise RuntimeError("Table state is inconsistent")

            reservation.status = ReservationStatus.SEATED

            return reservation.table

    def cancel_reservation(self, reservation_id: int):

        with self._lock:

            reservation = self._get(
                self._reservations, reservation_id, "reservation"
            )

            if reservation.status != ReservationStatus.CONFIRMED:
                raise ValueError("Reservation cannot be cancelled")

            if not reservation.table.try_transition(
                TableStatus.RESERVED,
                TableStatus.AVAILABLE
            ):
                raise RuntimeError("Table state is inconsistent")

            reservation.status = ReservationStatus.CANCELLED

    def seat_walk_in(self, party_size: int):

        if party_size <= 0:
            raise ValueError("Party size must be positive")

        with self._lock:

            candidates = sorted(
                (
                    t for t in self._tables.values()
                    if t.capacity >= party_size
                ),
                key=lambda t: (t.capacity, t.id)
            )

        for table in candidates:

            if table.try_transition(
                TableStatus.AVAILABLE,
                TableStatus.OCCUPIED
            ):
                return table

        raise RuntimeError("No suitable table available")

    # --------------------------------------------------------
    # Orders
    # --------------------------------------------------------

    def take_order(
        self,
        table_id: int,
        waiter_id: str,
        items: Dict[str, int]
    ):

        if not items:
            raise ValueError("Order cannot be empty")

        with self._lock:

            waiter = self._get(
                self._waiters, waiter_id, "waiter"
            )

            table = self._get(
                self._tables, table_id, "table"
            )

            if table.status != TableStatus.OCCUPIED:
                raise ValueError("Table is not occupied")

            if not self._chefs:
                raise RuntimeError("No chefs available")

            # Validate everything before allocating an ID.
            lines = []

            for item_id, quantity in items.items():

                if not isinstance(quantity, int) or quantity <= 0:
                    raise ValueError("Invalid quantity")

                menu_item = self._menu.get_item(item_id)
                lines.append((menu_item, quantity))

            chef = self._chefs[
                self._next_chef % len(self._chefs)
            ]

            order_id = self._next_order_id
            self._next_order_id += 1
            self._next_chef += 1

            order = Order(order_id, table_id, waiter, chef)

            for menu_item, quantity in lines:

                order_item = OrderItem(
                    menu_item, quantity, order_id, table_id
                )

                order_item.add_observer(waiter)
                order.add_item(order_item)

            self._orders[order_id] = order

        # Execute outside the facade lock.
        chef.prepare_order(order)

        return order

    def mark_order_ready(self, chef_id: str, order_id: int):

        with self._lock:

            chef = next(
                (c for c in self._chefs if c.id == chef_id),
                None
            )

            if chef is None:
                raise ValueError("Unknown chef")

            order = self._get(
                self._orders, order_id, "order"
            )

        if order.chef is not chef:
            raise PermissionError("Chef is not assigned to this order")

        chef.mark_ready(order)

    def serve_order(self, waiter_id: str, order_id: int):

        with self._lock:

            waiter = self._get(
                self._waiters, waiter_id, "waiter"
            )

            order = self._get(
                self._orders, order_id, "order"
            )

        waiter.serve_order(order)

    # --------------------------------------------------------
    # Billing and payment
    # --------------------------------------------------------

    def generate_bill(self, order_id: int):

        with self._lock:
            order = self._get(
                self._orders, order_id, "order"
            )

        if order.status != OrderStatus.SERVED:
            raise ValueError("Order must be served before billing")

        return self._bill_calculator.calculate(order)

    def pay(self, order_id: int, strategy: PaymentStrategy):

        bill = self.generate_bill(order_id)

        with self._lock:
            order = self._get(
                self._orders, order_id, "order"
            )

        if not order.begin_payment():
            raise ValueError("Payment already processed or in progress")

        success = False

        try:
            success = strategy.pay(bill.total)
        finally:
            order.finish_payment(success)

        if success:
            self._release_table_if_done(order.table_id)

        return success

    def _release_table_if_done(self, table_id: int):

        with self._lock:

            unpaid_orders = any(
                order.table_id == table_id
                and order.payment_status != PaymentStatus.PAID
                for order in self._orders.values()
            )

            if not unpaid_orders:

                self._tables[table_id].try_transition(
                    TableStatus.OCCUPIED,
                    TableStatus.AVAILABLE
                )

    # --------------------------------------------------------
    # Reporting
    # --------------------------------------------------------

    def sales_report(self):

        with self._lock:
            paid_orders = [
                order for order in self._orders.values()
                if order.payment_status == PaymentStatus.PAID
            ]

        sold = Counter()
        revenue = Decimal("0.00")

        for order in paid_orders:

            revenue += order.subtotal

            for item in order.items:
                sold[item.menu_item.name] += item.quantity

        return {
            "paid_orders": len(paid_orders),
            "item_revenue": revenue,
            "items_sold": dict(sold)
        }

    def table_snapshot(self):

        with self._lock:
            return list(self._tables.values())

    # --------------------------------------------------------
    # Helper
    # --------------------------------------------------------

    @staticmethod
    def _get(registry, key, label):

        obj = registry.get(key)

        if obj is None:
            raise ValueError(f"Unknown {label}: {key}")

        return obj


# ============================================================
# 15. DEMO
# ============================================================

def main():

    rms = RestaurantManagementSystem()

    # Setup
    rms.add_table(1, 2)
    rms.add_table(2, 4)
    rms.add_table(3, 6)

    rms.add_chef("C1", "Gordon")
    rms.add_chef("C2", "Julia")

    alice = rms.add_waiter("W1", "Alice")
    rms.add_waiter("W2", "Bob")

    rms.add_menu_item("PIZZA", "Pizza", "12.50")
    rms.add_menu_item("PASTA", "Pasta", "15.00")
    rms.add_menu_item("COKE", "Coke", "2.50")

    # 1. Reservation
    reservation = rms.reserve_table("Priya", 2)
    table = rms.seat_reservation(reservation.id)

    # 2. Take order
    order = rms.take_order(
        table.id,
        "W1",
        {"PIZZA": 2, "COKE": 1}
    )

    # 3. Food preparation
    rms.mark_order_ready("C1", order.id)

    assert len(alice.notifications) == 2

    # 4. Serve
    rms.serve_order("W1", order.id)

    # 5. Generate bill
    bill = rms.generate_bill(order.id)
    bill.print_bill()

    assert bill.total == Decimal("34.70")

    # 6. Payment
    assert rms.pay(order.id, CashPayment(40))

    assert order.payment_status == PaymentStatus.PAID
    assert table.status == TableStatus.AVAILABLE

    print("\nTable released successfully")

    # 7. Concurrent reservation test
    print("\nConcurrent reservation test")

    def try_reserve(i):

        try:
            return rms.reserve_table(f"Guest {i}", 2)
        except RuntimeError:
            return None

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(try_reserve, range(10)))

    winners = [r for r in results if r is not None]

    table_ids = [r.table.id for r in winners]

    assert len(table_ids) == len(set(table_ids))

    print(f"Successful reservations: {len(winners)}")
    print("No table was double-booked")

    print("\nSales report:")
    print(rms.sales_report())


if __name__ == "__main__":
    main()
