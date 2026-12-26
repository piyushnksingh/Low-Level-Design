"""
1. Why is NoteDispenser not an abstract class with separate subclasses for $100, $50 and $20?
Because the behavior is identical. Only the denomination and available note count differ.
A single parameterized class is simpler.

2. Why does the ATM own the current state instead of the state classes changing it directly?
Each state returns the next state. The ATM updates _current_state.
This keeps state transitions centralized in the context.

3. Why separate BankService and CashDispenser?
Because bank balance and physical ATM cash inventory are different resources.
A user might have sufficient bank balance while the ATM does not have the required denominations.
"""
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Optional


class OperationType(Enum):
    CHECK_BALANCE = "CHECK_BALANCE"
    WITHDRAW_CASH = "WITHDRAW_CASH"
    DEPOSIT_CASH = "DEPOSIT_CASH"
    
class Card:
    def __init__(self, card_number: str, pin: str):
        self._card_number = card_number
        self._pin = pin

    def get_card_number(self) -> str:
        return self._card_number

    def verify_pin(self, pin: str) -> bool:
        return self._pin == pin
    
class Account:
    def __init__(self, account_number: str, balance: float):
        self._account_number = account_number
        self._balance = balance

    def get_account_number(self) -> str:
        return self._account_number

    def get_balance(self) -> float:
        return self._balance

    def deposit(self, amount: float) -> bool:
        if amount <= 0:
            return False

        self._balance += amount
        return True

    def withdraw(self, amount: float) -> bool:
        if amount <= 0 or self._balance < amount:
            return False

        self._balance -= amount
        return True
    
class BankService:
    def __init__(self):
        self._accounts: Dict[str, Account] = {}
        self._cards: Dict[str, Card] = {}
        self._card_account_map: Dict[str, Account] = {}

    def create_account(
        self, account_number: str, initial_balance: float
    ) -> Account:
        account = Account(account_number, initial_balance)
        self._accounts[account_number] = account
        return account

    def create_card(self, card_number: str, pin: str) -> Card:
        card = Card(card_number, pin)
        self._cards[card_number] = card
        return card

    def link_card_to_account(self, card: Card, account: Account):
        self._card_account_map[card.get_card_number()] = account

    def authenticate_card(self, card_number: str) -> Optional[Card]:
        return self._cards.get(card_number)

    def authenticate(self, card: Card, pin: str) -> bool:
        return card.verify_pin(pin)

    def get_balance(self, card: Card) -> Optional[float]:
        account = self._card_account_map.get(card.get_card_number())

        if account is None:
            return None

        return account.get_balance()

    def withdraw_money(self, card: Card, amount: float) -> bool:
        account = self._card_account_map.get(card.get_card_number())

        if account is None:
            return False

        return account.withdraw(amount)

    def deposit_money(self, card: Card, amount: float) -> bool:
        account = self._card_account_map.get(card.get_card_number())

        if account is None:
            return False

        return account.deposit(amount)
    
class NoteDispenser:
    def __init__(self, denomination: int, num_notes: int):
        self._denomination = denomination
        self._num_notes = num_notes
        self._next_handler: Optional[NoteDispenser] = None
        
    def set_next_handler(self, next_handler: NoteDispenser):
        self._next_handler = next_handler
        
    def can_dispense(self, amount: int) -> bool:
        if amount == 0:
            return True
        
        notes_needed = min(amount // self._num_notes, self._num_notes)
        
        remaining_amount = amount - (notes_needed * self._denomination)
        
        if remaining_amount == 0:
            return True
        
        if self._next_handler is not None:
            return self._next_handler.can_dispense(remaining_amount)
        
        return False
        
    def dispense(self, amount: int) -> bool:
        notes_needed = min(amount // self._num_notes, self._num_notes)
        self._num_notes -= notes_needed
        
        if notes_needed > 0:
            print(f"Dispensing {notes_needed} "
                f"x ${self._denomination} note(s)")

        remaining_amount = amount - (notes_needed * self._denomination)

        if remaining_amount == 0:
            return True

        if self._next_handler is not None:
            return self._next_handler.dispense(remaining_amount)

        return False
        
class CashDispenser:
    def __init__(self, chain: NoteDispenser):
        self._chain = chain
        
    def can_dispense_cash(self, amount: int) -> bool:
        if amount <= 0 or amount % 10 != 0:
            return False
        
        return self._chain.can_dispense(amount)
    
    def dispense_cash(self, amount: int) -> bool:
        if self.can_dispense_cash(amount):
            return self._chain.dispense(amount)
        
        return False
    
class ATMState(ABC):
    @abstractmethod
    def insert_card(self, atm: ATM, card_number: str) -> ATMState:
        pass
    
    @abstractmethod
    def enter_pin(self, atm: ATM, pin: str) -> ATMState:
        pass
    
    @abstractmethod
    def select_operation(self, atm: ATM, op: OperationType, *args) -> ATMState:
        pass
    
    @abstractmethod
    def eject_card(self, atm: ATM) -> ATMState:
        pass
    
    @abstractmethod
    def get_state_name(self) -> str:
        pass
    
class IdleState(ATMState):
    
    def insert_card(self, atm: ATM, card_number: str) -> ATMState:
        print("\nCard has been inserted.")
        card = atm.get_bank_service().authenticate_card(card_number)

        if card is None:
            print("Error: Card not recognized.")
            return atm.idle_state

        atm.set_current_card(card)
        return atm.has_card_state

    def enter_pin(self, atm: ATM, pin: str) -> ATMState:
        print("Error: Please insert a card first.")
        return atm.idle_state

    def select_operation(
        self, atm: ATM, op: OperationType, *args
    ) -> ATMState:
        print("Error: Please insert a card first.")
        return atm.idle_state

    def eject_card(self, atm: ATM) -> ATMState:
        print("Error: No card is inserted.")
        return atm.idle_state

    def get_state_name(self) -> str:
        return "IDLE"
    
class HasCardState(ATMState):

    def insert_card(self, atm: ATM, card_number: str) -> ATMState:
        print("Error: A card is already inserted.")
        return atm.has_card_state

    def enter_pin(self, atm: ATM, pin: str) -> ATMState:
        print("Authenticating PIN...")

        card = atm.get_current_card()

        if card is not None and atm.get_bank_service().authenticate(card, pin):
            print("Authentication successful.")
            return atm.authenticated_state

        print("Authentication failed: Incorrect PIN.")
        return self.eject_card(atm)

    def select_operation(
        self, atm: ATM, op: OperationType, *args
    ) -> ATMState:
        print("Error: Please enter your PIN first.")
        return atm.has_card_state

    def eject_card(self, atm: ATM) -> ATMState:
        print("Card has been ejected.")

        atm.set_current_card(None)
        return atm.idle_state

    def get_state_name(self) -> str:
        return "HAS_CARD"

class AuthenticatedState(ATMState):

    def insert_card(self, atm: ATM, card_number: str) -> ATMState:
        print("Error: A card is already inserted.")
        return atm.authenticated_state

    def enter_pin(self, atm: ATM, pin: str) -> ATMState:
        print("Error: PIN has already been authenticated.")
        return atm.authenticated_state

    def select_operation(
        self, atm: ATM, op: OperationType, *args
    ) -> ATMState:

        if op == OperationType.CHECK_BALANCE:
            atm.check_balance()

        elif op == OperationType.WITHDRAW_CASH:
            if len(args) == 0 or not isinstance(args[0], int) or args[0] <= 0:
                print("Error: Invalid withdrawal amount.")
                return atm.authenticated_state

            atm.withdraw_cash(args[0])

        elif op == OperationType.DEPOSIT_CASH:
            if len(args) == 0 or not isinstance(args[0], (int, float)) or args[0] <= 0:
                print("Error: Invalid deposit amount.")
                return atm.authenticated_state

            atm.deposit_cash(args[0])

        else:
            print("Error: Invalid operation selected.")

        # Keep the session active.
        # The user can perform more operations or eject the card.
        return atm.authenticated_state

    def eject_card(self, atm: ATM) -> ATMState:
        print("Session ended. Card has been ejected.")

        atm.set_current_card(None)
        return atm.idle_state

    def get_state_name(self) -> str:
        return "AUTHENTICATED"

class ATM:
    def __init__(self):
        self.idle_state = IdleState()
        self.has_card_state = HasCardState()
        self.authenticated_state = AuthenticatedState()

        self._current_state: ATMState = self.idle_state
        self._current_card: Optional[Card] = None

        self._bank_service = BankService()

        # Create the denomination chain.
        hundreds = NoteDispenser(100, 10)
        fifties = NoteDispenser(50, 20)
        twenties = NoteDispenser(20, 30)

        hundreds.set_next_handler(fifties)
        fifties.set_next_handler(twenties)

        self._cash_dispenser = CashDispenser(hundreds)

    def set_current_card(self, card: Optional[Card]):
        self._current_card = card

    def get_current_card(self) -> Optional[Card]:
        return self._current_card

    def get_bank_service(self) -> BankService:
        return self._bank_service

    # State delegation methods.
    def insert_card(self, card_number: str):
        self._current_state = self._current_state.insert_card(
            self, card_number)

    def enter_pin(self, pin: str):
        self._current_state = self._current_state.enter_pin(
            self, pin)

    def select_operation(self, op: OperationType, *args):
        self._current_state = self._current_state.select_operation(
            self, op, *args)

    def eject_card(self):
        self._current_state = self._current_state.eject_card(self)

    # ATM operations.
    def check_balance(self):
        if self._current_card is None:
            return

        balance = self._bank_service.get_balance(self._current_card)

        if balance is None:
            print("Error: No bank account linked to this card.")
            return

        print(f"Your current balance is: ${balance:.2f}")

    def withdraw_cash(self, amount: int):
        if self._current_card is None:
            return

        balance = self._bank_service.get_balance(self._current_card)

        if balance is None or amount > balance:
            print("Error: Insufficient account balance.")
            return

        # Check ATM cash availability before debiting the account.
        if not self._cash_dispenser.can_dispense_cash(amount):
            print("Error: ATM cannot dispense the requested amount.")
            return

        # Debit the bank account.
        if not self._bank_service.withdraw_money(self._current_card, amount):
            print("Error: Withdrawal failed.")
            return

        # Dispense cash.
        if not self._cash_dispenser.dispense_cash(amount):
            # Roll back the debit in this simplified implementation.
            self._bank_service.deposit_money(self._current_card, amount)
            print("Error: Cash dispensing failed. Amount refunded.")
            return

        print(f"Successfully withdrew ${amount}.")

    def deposit_cash(self, amount: float):
        if self._current_card is None:
            return

        if self._bank_service.deposit_money(self._current_card, amount):
            print(f"Successfully deposited ${amount:.2f}.")
        else:
            print("Error: Deposit failed.")

    def print_status(self):
        card_number = (
            self._current_card.get_card_number()
            if self._current_card else "None"
        )

        print(
            f"--- ATM Status: "
            f"state={self._current_state.get_state_name()}, "
            f"card={card_number} ---"
        )

def main():

    atm = ATM()

    # Set up sample bank data.
    bank_service = atm.get_bank_service()

    account1 = bank_service.create_account("1234567890", 1000.0)
    card1 = bank_service.create_card(
        "1234-5678-9012-3456", "1234"
    )
    bank_service.link_card_to_account(card1, account1)

    account2 = bank_service.create_account("9876543210", 500.0)
    card2 = bank_service.create_card(
        "9876-5432-1098-7654", "4321"
    )
    bank_service.link_card_to_account(card2, account2)

    atm.print_status()

    print("\n=== Check Balance ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("1234")
    atm.select_operation(OperationType.CHECK_BALANCE)
    atm.eject_card()

    print("\n=== Withdraw Cash ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("1234")
    atm.select_operation(OperationType.WITHDRAW_CASH, 570)
    atm.eject_card()

    print("\n=== Deposit Cash ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("1234")
    atm.select_operation(OperationType.DEPOSIT_CASH, 200)
    atm.eject_card()

    print("\n=== Check Balance Again ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("1234")
    atm.select_operation(OperationType.CHECK_BALANCE)
    atm.eject_card()

    print("\n=== Withdraw More Than Balance ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("1234")
    atm.select_operation(OperationType.WITHDRAW_CASH, 700)
    atm.eject_card()

    print("\n=== Incorrect PIN ===")
    atm.insert_card("1234-5678-9012-3456")
    atm.enter_pin("3425")

    atm.print_status()

if __name__ == "__main__":
    main()