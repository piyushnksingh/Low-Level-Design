from abc import abstractmethod, ABC
from enum import Enum
from typing import Dict, Optional


class Denomination(Enum):
    TEN = 10

    def get_value(self):
        return self.value

class ProductType(Enum):
    BEVERAGE = "BEVERAGE"
    SNACK = "SNACK"
    CHOCOLATE = "CHOCOLATE"
    OTHER = "OTHER"

class Product:
    def __init__(self, code: str, name: str, price: float,product_type: ProductType) -> None:
        if price <= 0:
            raise ValueError("Product price must be positive.")

        self.code = code
        self.name = name
        self.price = price
        self.product_type = product_type

class Inventory:
    def __init__(self):
        self._products: Dict[str, Product] = {}
        self._stock: Dict[str, int] = {}

    def add_product(self, product: Product, quantity: int):
        if quantity < 0:
            raise ValueError("Quantity cannot be negative.")

        self._products[product.code] = product
        self._stock[product.code] = self._stock.get(product.code, 0) + quantity

    def get_product(self, code: str):
        return self._products.get(code)

    def is_available(self, code: str):
        return self._stock.get(code, 0) > 0

    def restock(self, code: str, quantity: int):
        if code not in self._products:
            raise ValueError(f"Unknown product: {code}")

        if quantity <= 0:
            raise ValueError("Restock quantity must be positive.")

        self._stock[code] += quantity

    def get_stock(self, code: str) -> int:
        return self._stock.get(code, 0)

    def has_products(self) -> bool:
        return any(quantity > 0 for quantity in self._stock.values())

    def try_reserve(self, code: str) -> bool:
        if not self.is_available(code):
            return False

        self._stock[code] -= 1
        return True

class VendingMachineState(ABC):
    @abstractmethod
    def insert_money(self, machine: VendingMachine, denomination: Denomination):
        pass

    @abstractmethod
    def select_product(self, machine: VendingMachine, code: str):
        pass

    @abstractmethod
    def dispense(self, machine: VendingMachine):
        pass

    @abstractmethod
    def refund(self, machine: VendingMachine):
        pass

    @abstractmethod
    def refill(self, machine: VendingMachine, code: str, quantity: int):
        pass

    @abstractmethod
    def get_state_name(self):
        pass

class NoCoinState(VendingMachineState):
    def insert_money(self, machine: VendingMachine, denomination: Denomination):
        machine.add_balance(denomination.get_value())
        print(f"Inserted: {denomination.get_value()}")
        print(f"Current balance: {machine.get_balance()}")
        return machine.has_coin_state

    def select_product(self, machine: VendingMachine, code: str):
        print("Please insert money first.")
        return machine.no_coin_state

    def dispense(self, machine: VendingMachine):
        print("Please insert money first.")
        return machine.no_coin_state

    def refund(self, machine: VendingMachine):
        print("No money to refund.")
        return machine.no_coin_state

    def refill(self, machine: VendingMachine, code: str, quantity: int):
        print("Items refilling....")
        machine.inventory.restock(code, quantity)
        return machine.no_coin_state

    def get_state_name(self):
        return "NO_COIN"

class HasCoinState(VendingMachineState):
    def insert_money(self, machine: VendingMachine, denomination: Denomination):
        machine.add_balance(denomination.get_value())

        print(f"Inserted: {denomination.get_value()}")
        print(f"Current balance: {machine.get_balance()}")

        return machine.has_coin_state

    def select_product(self, machine: VendingMachine, code: str):
        product = machine.inventory.get_product(code)

        if product is None or not machine.inventory.is_available(code):
            print(f"Product '{code}' is unavailable.")
            return machine.has_coin_state

        machine.set_selected_product_code(code)

        print(f"Selected: {product.name}")
        print(f"Price: {product.price}")

        if machine.get_balance() < product.price:
            print("Insufficient balance. Please insert more money.")
        else:
            print("Sufficient balance. You can dispense the product.")

        return machine.has_coin_state

    def dispense(self, machine: VendingMachine):
        product = machine.get_selected_product()

        if product is None:
            print("Please select a product first.")
            return machine.has_coin_state

        if machine.get_balance() < product.price:
            print("Insufficient balance. Insert more money.")
            return machine.has_coin_state

        # Context will transition to DispenseState first.
        return machine.dispense_state

    def refund(self, machine: VendingMachine):
        amount = machine.get_balance()

        if amount > 0:
            print(f"Refunding: {amount}")

        machine.reset_transaction()
        return machine.no_coin_state

    def refill(self, machine: VendingMachine, code: str, quantity: int):
        print("Can't refill in this state")
        return machine.has_coin_state

    def get_state_name(self):
        return "HAS_COIN"

class DispenseState(VendingMachineState):
    def insert_money(self, machine: VendingMachine, denomination: Denomination):
        print("Please wait. Dispensing in progress.")
        return machine.dispense_state

    def select_product(self, machine: VendingMachine, code: str):
        print("Cannot select a product while dispensing.")
        return machine.dispense_state

    def dispense(self, machine: VendingMachine):
        product = machine.get_selected_product()
        code = machine.get_selected_product_code()

        if product is None or code is None:
            machine.reset_transaction()
            return machine.no_coin_state

        change = machine.get_balance() - product.price
        print(f"Dispensing: {product.name}")

        if change > 0:
            print(f"Returning change: {change}")

        machine.reset_transaction()
        return machine.no_coin_state

    def refund(self, machine: VendingMachine):
        print("Cannot refund while dispensing.")
        return machine.dispense_state

    def refill(self, machine: VendingMachine, code: str, quantity: int):
        print("Can't refill in this state")
        return machine.dispense_state

    def get_state_name(self):
        return "DISPENSE"

class SoldOutState(VendingMachineState):
    def insert_money(self, machine: VendingMachine, denomination: Denomination):
        print("Machine is sold out.")
        return machine.sold_out_state

    def select_product(self, machine: VendingMachine, code: str):
        print("Machine is sold out.")
        return machine.sold_out_state

    def dispense(self, machine: VendingMachine):
        print("Machine is sold out.")
        return machine.sold_out_state

    def refund(self, machine: VendingMachine):
        print("No active transaction to refund.")
        return machine.sold_out_state

    def refill(self, machine: VendingMachine, code: str, quantity: int):
        machine.inventory.restock(code, quantity)
        return machine.no_coin_state

    def get_state_name(self):
        return "SOLD_OUT"

class VendingMachine:
    def __init__(self, inventory: Inventory):
        self.inventory = inventory
        self._balance = 0
        self._selected_product_code: Optional[str] = None

        # Create state objects once.
        self.no_coin_state = NoCoinState()
        self.has_coin_state = HasCoinState()
        self.dispense_state = DispenseState()
        self.sold_out_state = SoldOutState()

        self._current_state = self.no_coin_state

    # ---------------- Transaction helpers ----------------

    def get_balance(self):
        return self._balance

    def add_balance(self, amount: int):
        self._balance += amount

    def get_selected_product_code(self):
        return self._selected_product_code

    def set_selected_product_code(self, code):
        self._selected_product_code = code

    def get_selected_product(self):
        if self._selected_product_code is None:
            return None

        return self.inventory.get_product(
            self._selected_product_code
        )

    def reset_transaction(self):
        self._balance = 0
        self._selected_product_code = None
        self._current_state = self.no_coin_state

    # ---------------- State helpers ----------------

    def insert_money(self, denomination: Denomination):
        self._current_state = self._current_state.insert_money(self, denomination)

    def select_product(self, code: str):
        self._current_state = self._current_state.select_product(self, code)

    def dispense(self):
        self._current_state = self._current_state.dispense(self)

    def refund(self):
        self._current_state = self._current_state.refund(self)

    def refill(self, code: str, quantity: int):
        self._current_state = self._current_state.refill(self, code, quantity)

    def get_state_name(self):
        return self._current_state.get_state_name()

    # ---------------- Public operations ----------------

    def is_sold_out(self):
        return self._current_state == self.sold_out_state


if __name__ == "__main__":

    inventory = Inventory()

    inventory.add_product(
        Product("P1", "Coke", 25, ProductType.BEVERAGE), 2
    )

    inventory.add_product(
        Product("P2", "Chips", 30, ProductType.SNACK), 2
    )

    inventory.add_product(
        Product("P3", "Chocolate", 20, ProductType.CHOCOLATE), 1
    )

    machine = VendingMachine(inventory)

    print("\nInitial State:", machine.get_state_name())

    # Attempt selection before payment.
    machine.select_product("P1")

    # Insert money first.
    machine.insert_money(Denomination.TEN)
    machine.insert_money(Denomination.TEN)
    machine.insert_money(Denomination.TEN)

    # Select product.
    machine.select_product("P1")

    # Dispense product.
    machine.dispense()

    print("\nState:", machine.get_state_name())
    print("Remaining Coke:", inventory.get_stock("P1"))

    # Another transaction: refund.
    machine.insert_money(Denomination.TEN)
    machine.select_product("P2")
    machine.refund()

    print("\nState:", machine.get_state_name())

    # Refill example.
    machine.refill("P1", 3)

    print("\nState:", machine.get_state_name())



