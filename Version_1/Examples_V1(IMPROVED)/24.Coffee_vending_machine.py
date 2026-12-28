
from abc import ABC, abstractmethod
from enum import Enum
from threading import Lock
from typing import Dict, List, Optional


# ============================================================
# 1. Enums
# ============================================================

class CoffeeType(Enum):
    ESPRESSO = "ESPRESSO"
    LATTE = "LATTE"
    CAPPUCCINO = "CAPPUCCINO"


class Ingredient(Enum):
    COFFEE_BEANS = "COFFEE_BEANS"
    WATER = "WATER"
    MILK = "MILK"
    SUGAR = "SUGAR"
    CARAMEL_SYRUP = "CARAMEL_SYRUP"


class ToppingType(Enum):
    EXTRA_SUGAR = "EXTRA_SUGAR"
    CARAMEL_SYRUP = "CARAMEL_SYRUP"


# ============================================================
# 2. Coffee and BasicCoffee
# ============================================================

class Coffee(ABC):

    @abstractmethod
    def get_description(self) -> str:
        pass

    @abstractmethod
    def get_price(self) -> int:
        pass

    @abstractmethod
    def get_recipe(self) -> Dict[Ingredient, int]:
        pass

    def prepare(self):
        print(f"Preparing {self.get_description()}...")


class BasicCoffee(Coffee):

    def __init__(
        self,
        name: str,
        price: int,
        recipe: Dict[Ingredient, int]
    ):
        self._name = name
        self._price = price
        self._recipe = dict(recipe)

    def get_description(self) -> str:
        return self._name

    def get_price(self) -> int:
        return self._price

    def get_recipe(self) -> Dict[Ingredient, int]:
        return dict(self._recipe)


# ============================================================
# 3. Decorator Pattern - Toppings
# ============================================================

class CoffeeDecorator(Coffee):

    COST = 0
    LABEL = ""
    EXTRA_INGREDIENTS: Dict[Ingredient, int] = {}

    def __init__(self, coffee: Coffee):
        self._coffee = coffee

    def get_description(self) -> str:
        return f"{self._coffee.get_description()} + {self.LABEL}"

    def get_price(self) -> int:
        return self._coffee.get_price() + self.COST

    def get_recipe(self) -> Dict[Ingredient, int]:
        recipe = self._coffee.get_recipe()

        for ingredient, quantity in self.EXTRA_INGREDIENTS.items():
            recipe[ingredient] = recipe.get(ingredient, 0) + quantity

        return recipe


class ExtraSugarDecorator(CoffeeDecorator):
    COST = 10
    LABEL = "Extra Sugar"
    EXTRA_INGREDIENTS = {Ingredient.SUGAR: 1}


class CaramelSyrupDecorator(CoffeeDecorator):
    COST = 30
    LABEL = "Caramel Syrup"
    EXTRA_INGREDIENTS = {Ingredient.CARAMEL_SYRUP: 10}


# ============================================================
# 4. Factory Pattern - CoffeeFactory
# ============================================================

class CoffeeFactory:

    MENU = {
        CoffeeType.ESPRESSO: (
            "Espresso", 150,
            {
                Ingredient.COFFEE_BEANS: 7,
                Ingredient.WATER: 30
            }
        ),

        CoffeeType.LATTE: (
            "Latte", 220,
            {
                Ingredient.COFFEE_BEANS: 7,
                Ingredient.WATER: 30,
                Ingredient.MILK: 150
            }
        ),

        CoffeeType.CAPPUCCINO: (
            "Cappuccino", 250,
            {
                Ingredient.COFFEE_BEANS: 7,
                Ingredient.WATER: 30,
                Ingredient.MILK: 100
            }
        )
    }

    TOPPINGS = {
        ToppingType.EXTRA_SUGAR: ExtraSugarDecorator,
        ToppingType.CARAMEL_SYRUP: CaramelSyrupDecorator
    }

    @staticmethod
    def create_coffee(
        coffee_type: CoffeeType,
        toppings: Optional[List[ToppingType]] = None
    ) -> Coffee:

        if coffee_type not in CoffeeFactory.MENU:
            raise ValueError("Invalid coffee type.")

        toppings = toppings or []

        if len(toppings) != len(set(toppings)):
            raise ValueError("Duplicate toppings are not allowed.")

        name, price, recipe = CoffeeFactory.MENU[coffee_type]
        coffee = BasicCoffee(name, price, recipe)

        for topping in toppings:
            decorator = CoffeeFactory.TOPPINGS.get(topping)

            if decorator is None:
                raise ValueError("Invalid topping.")

            coffee = decorator(coffee)

        return coffee

    @staticmethod
    def get_menu():
        return [
            (coffee_type, name, price)
            for coffee_type, (name, price, _) in CoffeeFactory.MENU.items()
        ]


# ============================================================
# 5. Observer Pattern - Inventory Alerts
# ============================================================

class InventoryObserver(ABC):

    @abstractmethod
    def on_low_stock(
        self,
        ingredient: Ingredient,
        remaining: int
    ):
        pass


class LowStockAlert(InventoryObserver):

    def on_low_stock(self, ingredient, remaining):
        print(
            f"[LOW STOCK] {ingredient.value}: "
            f"{remaining} units remaining."
        )


# ============================================================
# 6. Inventory
# ============================================================

class Inventory:

    def __init__(self, low_stock_threshold: int = 20):
        self._stock: Dict[Ingredient, int] = {}
        self._threshold = low_stock_threshold
        self._observers: List[InventoryObserver] = []
        self._lock = Lock()

    def add_observer(self, observer: InventoryObserver):
        with self._lock:
            self._observers.append(observer)

    def add_stock(self, ingredient: Ingredient, quantity: int):

        if quantity <= 0:
            raise ValueError("Stock quantity must be positive.")

        with self._lock:
            self._stock[ingredient] = (
                self._stock.get(ingredient, 0) + quantity
            )

    def get_stock(self, ingredient: Ingredient) -> int:
        with self._lock:
            return self._stock.get(ingredient, 0)

    def has_ingredients(self, recipe: Dict[Ingredient, int]) -> bool:
        with self._lock:
            return all(
                self._stock.get(ingredient, 0) >= quantity
                for ingredient, quantity in recipe.items()
            )

    def try_consume(self, recipe: Dict[Ingredient, int]) -> bool:
        # Check and deduct together to avoid stock race conditions.

        with self._lock:

            if not all(
                self._stock.get(ingredient, 0) >= quantity
                for ingredient, quantity in recipe.items()
            ):
                return False

            previous_stock = {
                ingredient: self._stock[ingredient]
                for ingredient in recipe
            }

            for ingredient, quantity in recipe.items():
                self._stock[ingredient] -= quantity

            # Notify only when stock crosses below the threshold.
            low_stock = [
                (ingredient, self._stock[ingredient])
                for ingredient in recipe
                if previous_stock[ingredient] >= self._threshold
                and self._stock[ingredient] < self._threshold
            ]

            observers = self._observers.copy()

        # Notify outside the lock.
        for ingredient, remaining in low_stock:
            for observer in observers:
                observer.on_low_stock(ingredient, remaining)

        return True


# ============================================================
# 7. State Pattern - Vending Machine States
# ============================================================

class VendingMachineState(ABC):

    @abstractmethod
    def select_coffee(self, machine, coffee):
        pass

    @abstractmethod
    def insert_money(self, machine, amount):
        pass

    @abstractmethod
    def dispense_coffee(self, machine):
        pass

    @abstractmethod
    def cancel(self, machine):
        pass

    @abstractmethod
    def get_state_name(self) -> str:
        pass


# ------------------------------------------------------------
# Ready State
# ------------------------------------------------------------

class ReadyState(VendingMachineState):

    def select_coffee(self, machine, coffee):

        if not machine.inventory.has_ingredients(coffee.get_recipe()):
            print("Coffee unavailable. Insufficient ingredients.")
            return machine.ready_state

        machine.selected_coffee = coffee

        print(
            f"Selected {coffee.get_description()}. "
            f"Price: ${coffee.get_price() / 100:.2f}"
        )

        return machine.awaiting_payment_state

    def insert_money(self, machine, amount):
        print("Select a coffee first.")
        machine.return_cash(amount)
        return machine.ready_state

    def dispense_coffee(self, machine):
        print("Select a coffee first.")
        return machine.ready_state

    def cancel(self, machine):
        print("Nothing to cancel.")
        return machine.ready_state

    def get_state_name(self):
        return "READY"


# ------------------------------------------------------------
# Awaiting Payment State
# ------------------------------------------------------------

class AwaitingPaymentState(VendingMachineState):

    def select_coffee(self, machine, coffee):
        print("A coffee is already selected.")
        return machine.awaiting_payment_state

    def insert_money(self, machine, amount):

        machine.money_inserted += amount
        price = machine.selected_coffee.get_price()

        print(
            f"Inserted ${amount / 100:.2f}. "
            f"Total: ${machine.money_inserted / 100:.2f}"
        )

        if machine.money_inserted >= price:
            return machine.paid_state

        return machine.awaiting_payment_state

    def dispense_coffee(self, machine):
        print("Insufficient payment.")
        return machine.awaiting_payment_state

    def cancel(self, machine):
        return machine.refund_and_reset()

    def get_state_name(self):
        return "AWAITING_PAYMENT"


# ------------------------------------------------------------
# Paid State
# ------------------------------------------------------------

class PaidState(VendingMachineState):

    def select_coffee(self, machine, coffee):
        print("Payment completed. Dispense or cancel first.")
        return machine.paid_state

    def insert_money(self, machine, amount):
        machine.money_inserted += amount
        print("Additional money accepted.")
        return machine.paid_state

    def dispense_coffee(self, machine):

        coffee = machine.selected_coffee

        # Recheck and consume ingredients atomically.
        if not machine.inventory.try_consume(coffee.get_recipe()):
            print("Ingredients unavailable. Refunding payment.")
            return machine.refund_and_reset()

        coffee.prepare()
        machine.coffees_dispensed += 1

        change = machine.money_inserted - coffee.get_price()
        machine.return_cash(change)

        machine.reset()

        print("Coffee dispensed successfully.")

        return machine.ready_state

    def cancel(self, machine):
        return machine.refund_and_reset()

    def get_state_name(self):
        return "PAID"


# ============================================================
# 8. CoffeeVendingMachine - Singleton + Facade
# ============================================================

class CoffeeVendingMachine:

    _instance = None
    _instance_lock = Lock()

    def __init__(self):

        if CoffeeVendingMachine._instance is not None:
            raise RuntimeError("Use get_instance().")

        self.inventory = Inventory()

        self.selected_coffee: Optional[Coffee] = None
        self.money_inserted = 0
        self.cash_returned = 0
        self.coffees_dispensed = 0

        self._lock = Lock()

        self.ready_state = ReadyState()
        self.awaiting_payment_state = AwaitingPaymentState()
        self.paid_state = PaidState()

        self._state = self.ready_state

    @staticmethod
    def get_instance():

        if CoffeeVendingMachine._instance is None:
            with CoffeeVendingMachine._instance_lock:

                if CoffeeVendingMachine._instance is None:
                    CoffeeVendingMachine._instance = (
                        CoffeeVendingMachine()
                    )

        return CoffeeVendingMachine._instance

    # Internal helpers. Called while machine lock is held.

    def reset(self):
        self.selected_coffee = None
        self.money_inserted = 0

    def return_cash(self, amount: int):

        if amount > 0:
            self.cash_returned += amount
            print(f"Returning ${amount / 100:.2f}.")

    def refund_and_reset(self):
        self.return_cash(self.money_inserted)
        self.reset()
        return self.ready_state

    # Public facade methods.

    def get_menu(self):
        return CoffeeFactory.get_menu()

    def select_coffee(
        self,
        coffee_type: CoffeeType,
        toppings: Optional[List[ToppingType]] = None
    ):

        coffee = CoffeeFactory.create_coffee(coffee_type, toppings)

        with self._lock:
            self._state = self._state.select_coffee(self, coffee)

    def insert_money(self, amount: int):

        if amount <= 0:
            raise ValueError("Amount must be positive.")

        with self._lock:
            self._state = self._state.insert_money(self, amount)

    def dispense_coffee(self):

        with self._lock:
            self._state = self._state.dispense_coffee(self)

    def cancel(self):

        with self._lock:
            self._state = self._state.cancel(self)

    def get_state_name(self):

        with self._lock:
            return self._state.get_state_name()


# ============================================================
# 9. Demo
# ============================================================

def main():

    machine = CoffeeVendingMachine.get_instance()

    # Set up inventory and low-stock observer.
    machine.inventory.add_observer(LowStockAlert())

    machine.inventory.add_stock(Ingredient.COFFEE_BEANS, 100)
    machine.inventory.add_stock(Ingredient.WATER, 1000)
    machine.inventory.add_stock(Ingredient.MILK, 500)
    machine.inventory.add_stock(Ingredient.SUGAR, 100)
    machine.inventory.add_stock(Ingredient.CARAMEL_SYRUP, 100)

    print("=== MENU ===")

    for _, name, price in machine.get_menu():
        print(f"{name}: ${price / 100:.2f}")

    print("\n=== ORDER: LATTE WITH TOPPINGS ===")

    machine.select_coffee(
        CoffeeType.LATTE,
        [
            ToppingType.CARAMEL_SYRUP,
            ToppingType.EXTRA_SUGAR
        ]
    )

    # Latte 220 + caramel 30 + sugar 10 = 260 cents.
    machine.insert_money(100)
    machine.insert_money(200)

    machine.dispense_coffee()

    print(f"State: {machine.get_state_name()}")
    print(f"Cash returned: ${machine.cash_returned / 100:.2f}")

    print("\n=== CANCEL AN ORDER ===")

    machine.select_coffee(CoffeeType.ESPRESSO)
    machine.insert_money(100)
    machine.cancel()

    print(f"State: {machine.get_state_name()}")
    print(f"Cash returned: ${machine.cash_returned / 100:.2f}")

    print("\n=== INVALID PAYMENT ===")

    try:
        machine.insert_money(-50)
    except ValueError as error:
        print(error)


if __name__ == "__main__":
    main()
