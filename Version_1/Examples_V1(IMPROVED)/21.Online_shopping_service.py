
from abc import ABC, abstractmethod
from enum import Enum
from threading import Lock
from itertools import count


# --------------------------------------------------
# Enums and Exceptions
# --------------------------------------------------

class ProductCategory(Enum):
    ELECTRONICS = "ELECTRONICS"
    BOOKS = "BOOKS"
    CLOTHING = "CLOTHING"
    HOME_GOODS = "HOME_GOODS"


class OrderStatus(Enum):
    PLACED = "PLACED"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    RETURNED = "RETURNED"


class OutOfStockException(Exception):
    pass


# --------------------------------------------------
# 1. Product
# --------------------------------------------------

class Product:
    def __init__(self, product_id, name, price, category):
        self.product_id = product_id
        self.name = name
        self.price = price
        self.category = category

    def get_base_product_id(self):
        return self.product_id

    @property
    def is_gift_wrapped(self):
        return False


# --------------------------------------------------
# 2. ProductDecorator
# --------------------------------------------------

class ProductDecorator(ABC):
    def __init__(self, product):
        self.product = product

    @property
    @abstractmethod
    def name(self):
        pass

    @property
    @abstractmethod
    def price(self):
        pass

    @property
    def category(self):
        return self.product.category

    def get_base_product_id(self):
        return self.product.get_base_product_id()

    @property
    def is_gift_wrapped(self):
        return self.product.is_gift_wrapped


# --------------------------------------------------
# 3. GiftWrapDecorator
# --------------------------------------------------

class GiftWrapDecorator(ProductDecorator):
    GIFT_WRAP_CHARGE = 50

    @property
    def name(self):
        return f"{self.product.name} (Gift Wrapped)"

    @property
    def price(self):
        return self.product.price + self.GIFT_WRAP_CHARGE

    @property
    def is_gift_wrapped(self):
        return True


# --------------------------------------------------
# 4. CartItem
# --------------------------------------------------

class CartItem:
    def __init__(self, product, quantity):
        self.product = product
        self.quantity = quantity


# --------------------------------------------------
# 5. ShoppingCart
# --------------------------------------------------

class ShoppingCart:
    def __init__(self):
        # Normal and gift-wrapped versions are separate cart entries.
        self._items = {}

    def add_item(self, product, quantity=1):
        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        key = (
            product.get_base_product_id(),
            product.is_gift_wrapped
        )

        if key in self._items:
            self._items[key].quantity += quantity
        else:
            self._items[key] = CartItem(product, quantity)

    def get_items(self):
        return list(self._items.values())

    def get_total(self):
        return sum(
            item.product.price * item.quantity
            for item in self._items.values()
        )

    def clear(self):
        self._items.clear()

    def is_empty(self):
        return len(self._items) == 0


# --------------------------------------------------
# 6. Address
# --------------------------------------------------

class Address:
    def __init__(self, street, city, state, pincode):
        self.street = street
        self.city = city
        self.state = state
        self.pincode = pincode


# --------------------------------------------------
# 7. Customer
# --------------------------------------------------

class Customer:
    def __init__(self, customer_id, name, address):
        self.customer_id = customer_id
        self.name = name
        self.address = address
        self.cart = ShoppingCart()
        self._lock = Lock()

    def update(self, message):
        print(f"[NOTIFICATION] {self.name}: {message}")


# --------------------------------------------------
# 8. InventoryService
# --------------------------------------------------

class InventoryService:
    def __init__(self):
        self._stock = {}
        self._lock = Lock()

    def add_stock(self, product_id, quantity):
        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        with self._lock:
            self._stock[product_id] = (
                self._stock.get(product_id, 0) + quantity
            )

    def reserve_stock(self, items):
        # Aggregate quantities by base product ID.
        required = {}

        for item in items:
            product_id = item.product.get_base_product_id()
            required[product_id] = (
                required.get(product_id, 0) + item.quantity
            )

        with self._lock:
            # Validate all products before deducting any stock.
            for product_id, quantity in required.items():
                if self._stock.get(product_id, 0) < quantity:
                    raise OutOfStockException(
                        f"Insufficient stock for product {product_id}"
                    )

            for product_id, quantity in required.items():
                self._stock[product_id] -= quantity

    def restock(self, items):
        # Restore stock from cart items.
        required = {}

        for item in items:
            product_id = item.product.get_base_product_id()
            required[product_id] = (
                required.get(product_id, 0) + item.quantity
            )

        with self._lock:
            for product_id, quantity in required.items():
                self._stock[product_id] = (
                    self._stock.get(product_id, 0) + quantity
                )

    def restock_from_order(self, order_items):
        # Restore stock using the order's item snapshots.
        with self._lock:
            for item in order_items:
                product_id = item["product_id"]
                quantity = item["quantity"]

                self._stock[product_id] = (
                    self._stock.get(product_id, 0) + quantity
                )

    def get_stock(self, product_id):
        with self._lock:
            return self._stock.get(product_id, 0)


# --------------------------------------------------
# 9. PaymentStrategy
# --------------------------------------------------

class PaymentStrategy(ABC):
    @abstractmethod
    def pay(self, amount):
        pass


# --------------------------------------------------
# 10. CreditCardPayment
# --------------------------------------------------

class CreditCardPayment(PaymentStrategy):
    def pay(self, amount):
        print(f"Paid Rs. {amount} using Credit Card")
        return True


# --------------------------------------------------
# 11. UPIPayment
# --------------------------------------------------

class UPIPayment(PaymentStrategy):
    def pay(self, amount):
        print(f"Paid Rs. {amount} using UPI")
        return True


# --------------------------------------------------
# 12. OrderObserver
# --------------------------------------------------

class OrderObserver(ABC):
    @abstractmethod
    def update(self, message):
        pass


# --------------------------------------------------
# 13. CustomerNotification
# --------------------------------------------------

class CustomerNotification(OrderObserver):
    def __init__(self, customer):
        self.customer = customer

    def update(self, message):
        self.customer.update(message)


# --------------------------------------------------
# 14. OrderState
# --------------------------------------------------

class OrderState(ABC):
    @property
    @abstractmethod
    def status(self):
        pass

    def ship(self, order):
        raise ValueError("Order cannot be shipped in this state")

    def deliver(self, order):
        raise ValueError("Order cannot be delivered in this state")

    def cancel(self, order):
        raise ValueError("Order cannot be cancelled in this state")

    def return_order(self, order):
        raise ValueError("Order cannot be returned in this state")


# --------------------------------------------------
# 15. PlacedState
# --------------------------------------------------

class PlacedState(OrderState):
    @property
    def status(self):
        return OrderStatus.PLACED

    def ship(self, order):
        order._set_state(ShippedState())

    def cancel(self, order):
        order._set_state(CancelledState())


# --------------------------------------------------
# 16. ShippedState
# --------------------------------------------------

class ShippedState(OrderState):
    @property
    def status(self):
        return OrderStatus.SHIPPED

    def deliver(self, order):
        order._set_state(DeliveredState())


# --------------------------------------------------
# 17. DeliveredState
# --------------------------------------------------

class DeliveredState(OrderState):
    @property
    def status(self):
        return OrderStatus.DELIVERED

    def return_order(self, order):
        order._set_state(ReturnedState())


# --------------------------------------------------
# 18. CancelledState
# --------------------------------------------------

class CancelledState(OrderState):
    @property
    def status(self):
        return OrderStatus.CANCELLED


# --------------------------------------------------
# 19. ReturnedState
# --------------------------------------------------

class ReturnedState(OrderState):
    @property
    def status(self):
        return OrderStatus.RETURNED


# --------------------------------------------------
# 20. Order
# --------------------------------------------------

class Order:
    def __init__(
        self,
        order_id,
        customer,
        items,
        total_amount
    ):
        self.order_id = order_id
        self.customer = customer

        # Purchase-time snapshots; no separate OrderLineItem class.
        self.items = items

        self.total_amount = total_amount
        self._state = PlacedState()

        self._observers = [
            CustomerNotification(customer)
        ]

    @property
    def status(self):
        return self._state.status

    def add_observer(self, observer):
        self._observers.append(observer)

    def _notify(self):
        message = (
            f"Order {self.order_id} status updated to {self.status.value}"
        )

        for observer in self._observers:
            observer.update(message)

    def _set_state(self, new_state):
        self._state = new_state
        self._notify()

    def ship(self):
        self._state.ship(self)

    def deliver(self):
        self._state.deliver(self)

    def cancel(self):
        self._state.cancel(self)

    def return_order(self):
        self._state.return_order(self)


# --------------------------------------------------
# 21. OnlineShoppingSystem
# --------------------------------------------------

class OnlineShoppingSystem:
    def __init__(self):
        self._products = {}
        self._customers = {}
        self._orders = {}

        self.inventory = InventoryService()
        self._order_id_counter = count(1)

    def add_product(self, product, stock_quantity):
        self._products[product.product_id] = product
        self.inventory.add_stock(
            product.product_id,
            stock_quantity
        )

    def add_customer(self, customer):
        self._customers[customer.customer_id] = customer

    def add_to_cart(
        self,
        customer_id,
        product_id,
        quantity=1,
        gift_wrap=False
    ):
        customer = self._customers[customer_id]
        product = self._products[product_id]

        if gift_wrap:
            product = GiftWrapDecorator(product)

        customer.cart.add_item(product, quantity)

    def checkout(self, customer_id, payment_strategy):
        customer = self._customers[customer_id]

        # Prevent concurrent checkout on the same customer's cart.
        with customer._lock:
            if customer.cart.is_empty():
                raise ValueError("Shopping cart is empty")

            cart_items = customer.cart.get_items()
            total_amount = customer.cart.get_total()

            # Reserve inventory before payment.
            self.inventory.reserve_stock(cart_items)

            try:
                payment_success = payment_strategy.pay(total_amount)

                if not payment_success:
                    raise ValueError("Payment failed")

            except Exception:
                # Restore reserved stock exactly once.
                self.inventory.restock(cart_items)
                raise

            # Capture purchased product details at checkout time.
            order_items = [
                {
                    "product_id": item.product.get_base_product_id(),
                    "product_name": item.product.name,
                    "category": item.product.category,
                    "quantity": item.quantity,
                    "unit_price": item.product.price
                }
                for item in cart_items
            ]

            order_id = next(self._order_id_counter)

            order = Order(
                order_id=order_id,
                customer=customer,
                items=order_items,
                total_amount=total_amount
            )

            # Centralized order history.
            self._orders[order_id] = order

            customer.cart.clear()

            print(f"Order {order_id} placed successfully")
            return order

    def ship_order(self, order_id):
        self._orders[order_id].ship()

    def deliver_order(self, order_id):
        self._orders[order_id].deliver()

    def cancel_order(self, order_id):
        order = self._orders[order_id]

        # State transition must succeed before restoring stock.
        order.cancel()
        self.inventory.restock_from_order(order.items)

    def return_order(self, order_id):
        order = self._orders[order_id]

        # State transition must succeed before restoring stock.
        order.return_order()
        self.inventory.restock_from_order(order.items)

    def get_order(self, order_id):
        return self._orders.get(order_id)

    def get_customer_orders(self, customer_id):
        return [
            order
            for order in self._orders.values()
            if order.customer.customer_id == customer_id
        ]


# --------------------------------------------------
# 22. Demo
# --------------------------------------------------

if __name__ == "__main__":

    system = OnlineShoppingSystem()

    # Create products.
    laptop = Product(
        101,
        "Laptop",
        50000,
        ProductCategory.ELECTRONICS
    )

    book = Product(
        102,
        "Design Patterns",
        1000,
        ProductCategory.BOOKS
    )

    system.add_product(laptop, 5)
    system.add_product(book, 10)

    # Create customer.
    address = Address(
        "MG Road",
        "Hyderabad",
        "Telangana",
        "500001"
    )

    customer = Customer(1, "Piyush", address)
    system.add_customer(customer)

    # Add products to cart.
    system.add_to_cart(1, 101, quantity=1)
    system.add_to_cart(
        1,
        102,
        quantity=2,
        gift_wrap=True
    )

    # Checkout.
    order = system.checkout(
        1,
        UPIPayment()
    )

    print("\nOrder details:")
    print("Order ID:", order.order_id)
    print("Status:", order.status.value)
    print("Total:", order.total_amount)

    for item in order.items:
        print(item)

    # Order lifecycle.
    print("\nUpdating order status:")
    system.ship_order(order.order_id)
    system.deliver_order(order.order_id)

    # Retrieve customer's order history.
    print("\nCustomer order history:")

    for customer_order in system.get_customer_orders(1):
        print(
            customer_order.order_id,
            customer_order.status.value,
            customer_order.total_amount
        )

    # Return delivered order.
    print("\nReturning order:")
    system.return_order(order.order_id)

    print("Final order status:", order.status.value)

    # Check restored inventory.
    print("\nInventory after return:")
    print("Laptop stock:", system.inventory.get_stock(101))
    print("Book stock:", system.inventory.get_stock(102))
