"""
MUST READ : https://chatgpt.com/share/6b379f75-ed5c-83ec-896c-27f03f411de1
STATE DESIGN PATTERN

Definition:
A behavioral design pattern that allows an object to change
its behavior based on its internal state.

Key Components:
1. State Interface: Defines common operations.
2. Concrete States: Implements state-specific behavior.
3. Context: Maintains current state and delegates operations.

Working:
1. Context delegates requests to the current state.
2. Current state executes the operation.
3. State decides the next state.
4. Context updates its current state.

Real-World Examples:
- Vending Machine: NoCoin, HasCoin, Dispensing, SoldOut.
- Traffic Signal: Red, Yellow, Green.
- Order: Placed, Shipped, Delivered, Cancelled.
- ATM: Idle, CardInserted, PINVerified.

Advantages:
- Avoids complex if-else conditions.
- Encapsulates state-specific behavior.
- Improves maintainability and extensibility.
- Follows Open/Closed Principle.

When to Use:
When an object's behavior changes depending on
its current state and it has multiple state transitions.

State vs Strategy:
State -> Behavior changes based on internal state.
Strategy -> Behavior changes based on selected algorithm.
"""

from abc import ABC, abstractmethod

# Abstract State Interface
class VendingState(ABC):
    @abstractmethod
    def insert_coin(self, machine, coin):
        pass

    @abstractmethod
    def select_item(self, machine):
        pass

    @abstractmethod
    def return_coin(self, machine):
        pass

    @abstractmethod
    def dispense(self, machine):
        pass

    @abstractmethod
    def refill(self, machine, quantity):
        pass

    @abstractmethod
    def get_state_name(self):
        pass


# Context Class - Vending Machine
class VendingMachine:
    def __init__(self, item_count, item_price):
        self.item_count = item_count
        self.item_price = item_price
        self.inserted_coins = 0

        # Create state objects
        self.no_coin_state = NoCoinState()
        self.has_coin_state = HasCoinState()
        self.dispense_state = DispenseState()
        self.sold_out_state = SoldOutState()

        # Set initial state
        if item_count > 0:
            self.current_state = self.no_coin_state
        else:
            self.current_state = self.sold_out_state

    # Delegate operations to current state
    def insert_coin(self, coin):
        self.current_state = self.current_state.insert_coin(self, coin)

    def select_item(self):
        self.current_state = self.current_state.select_item(self)

    def dispense(self):
        self.current_state = self.current_state.dispense(self)

    def return_coin(self):
        self.current_state = self.current_state.return_coin(self)

    def refill(self, quantity):
        self.current_state = self.current_state.refill(self, quantity)

    # Print machine status
    def print_status(self):
        print("\n--- Vending Machine Status ---")
        print(f"Items remaining: {self.item_count}")
        print(f"Inserted coin: Rs {self.inserted_coins}")
        print(f"Current state: {self.current_state.get_state_name()}\n")


# Concrete State: No Coin Inserted
class NoCoinState(VendingState):
    def insert_coin(self, machine, coin):
        machine.inserted_coins = coin
        print(f"Coin inserted. Current balance: Rs {coin}")
        return machine.has_coin_state

    def select_item(self, machine):
        print("Please insert coin first!")
        return machine.no_coin_state

    def dispense(self, machine):
        print("Please insert coin and select item first!")
        return machine.no_coin_state

    def return_coin(self, machine):
        print("No coin to return!")
        return machine.no_coin_state

    def refill(self, machine, quantity):
        print("Items refilling")
        machine.item_count += quantity
        return machine.no_coin_state

    def get_state_name(self):
        return "NO_COIN"


# Concrete State: Coin Inserted
class HasCoinState(VendingState):

    def insert_coin(self, machine, coin):
        machine.inserted_coins += coin
        print(
            f"Additional coin inserted. Current balance: "
            f"Rs {machine.inserted_coins}"
        )
        return machine.has_coin_state

    def select_item(self, machine):
        if machine.inserted_coins >= machine.item_price:
            print("Item selected. Dispensing...")

            change = machine.inserted_coins - machine.item_price

            if change > 0:
                print(f"Change returned: Rs {change}")

            machine.inserted_coins = 0

            return machine.dispense_state

        else:
            needed = machine.item_price - machine.inserted_coins
            print(f"Insufficient funds. Need Rs {needed} more.")
            return machine.has_coin_state

    def dispense(self, machine):
        print("Please select an item first!")
        return machine.has_coin_state

    def return_coin(self, machine):
        print(f"Coin returned: Rs {machine.inserted_coins}")
        machine.inserted_coins = 0
        return machine.no_coin_state

    def refill(self, machine, quantity):
        print("Can't refill in this state")
        return machine.has_coin_state

    def get_state_name(self):
        return "HAS_COIN"


# Concrete State: Item Sold
class DispenseState(VendingState):

    def insert_coin(self, machine, coin):
        print(
            f"Please wait, already dispensing item. "
            f"Coin returned: Rs {coin}"
        )
        return machine.dispense_state

    def select_item(self, machine):
        print("Already dispensing item. Please wait.")
        return machine.dispense_state

    def dispense(self, machine):
        print("Item dispensed!")
        machine.item_count -= 1

        if machine.item_count > 0:
            return machine.no_coin_state

        else:
            print("Machine is now sold out!")
            return machine.sold_out_state

    def return_coin(self, machine):
        print("Cannot return coin while dispensing item!")
        return machine.dispense_state

    def refill(self, machine, quantity):
        print("Can't refill in this state")
        return machine.dispense_state

    def get_state_name(self):
        return "DISPENSING"


# Concrete State: Sold Out
class SoldOutState(VendingState):

    def insert_coin(self, machine, coin):
        print(f"Machine is sold out. Coin returned: Rs {coin}")
        return machine.sold_out_state

    def select_item(self, machine):
        print("Machine is sold out!")
        return machine.sold_out_state

    def dispense(self, machine):
        print("Machine is sold out!")
        return machine.sold_out_state

    def return_coin(self, machine):
        print("Machine is sold out. No coin inserted.")
        return machine.sold_out_state

    def refill(self, machine, quantity):
        print("Items refilling")
        machine.item_count += quantity
        return machine.no_coin_state

    def get_state_name(self):
        return "SOLD_OUT"

# Main
if __name__ == "__main__":

    print("=== Water Bottle VENDING MACHINE ===")

    item_count = 2
    item_price = 20

    machine = VendingMachine(item_count, item_price)
    machine.print_status()

    print("1. Trying to select item without coin:")
    machine.select_item()
    machine.print_status()

    print("2. Inserting coin:")
    machine.insert_coin(10)
    machine.print_status()

    print("3. Selecting item with insufficient funds:")
    machine.select_item()
    machine.print_status()

    print("4. Adding more coins:")
    machine.insert_coin(10)
    machine.print_status()

    print("5. Selecting item Now:")
    machine.select_item()
    machine.print_status()

    print("6. Dispensing item:")
    machine.dispense()
    machine.print_status()

    print("7. Buying last item:")
    machine.insert_coin(20)
    machine.select_item()
    machine.dispense()
    machine.print_status()

    print("8. Trying to use sold out machine:")
    machine.insert_coin(5)

    print("9. Refilling sold out machine:")
    machine.refill(2)
    machine.print_status()

