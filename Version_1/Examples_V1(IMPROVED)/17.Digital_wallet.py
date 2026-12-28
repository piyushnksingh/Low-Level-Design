"""
Digital Wallet Service - Low Level Design

Patterns used:
1. Strategy - PaymentMethod
2. Facade - DigitalWallet

Core concepts:
- Thread-safe balance management
- Atomic transfers using ordered locks
- Multi-currency support
- Transaction history
"""

import threading
import uuid

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Dict, List, Optional


# ----------------------------------------------------------------------------
# 1. Currency and TransactionType
# ----------------------------------------------------------------------------

class Currency(Enum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"


class TransactionType(Enum):
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
    TRANSFER = "TRANSFER"


# ----------------------------------------------------------------------------
# 2. Exceptions
# ----------------------------------------------------------------------------

class InsufficientFundsException(Exception):
    pass


# ----------------------------------------------------------------------------
# 3. CurrencyConverter
# ----------------------------------------------------------------------------

class CurrencyConverter:

    # Units of each currency per 1 USD
    RATES = {
        Currency.USD: Decimal("1.00"),
        Currency.EUR: Decimal("0.85"),
        Currency.GBP: Decimal("0.72"),
        Currency.JPY: Decimal("110.00"),
    }

    @staticmethod
    def convert(amount: Decimal, source: Currency,
                target: Currency) -> Decimal:

        if source == target:
            return amount

        if source not in CurrencyConverter.RATES:
            raise ValueError("Unsupported source currency.")

        if target not in CurrencyConverter.RATES:
            raise ValueError("Unsupported target currency.")

        amount_in_usd = amount / CurrencyConverter.RATES[source]

        converted = amount_in_usd * CurrencyConverter.RATES[target]

        return converted.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )


# ----------------------------------------------------------------------------
# 4. User
# ----------------------------------------------------------------------------

class User:

    def __init__(self, user_id: str, name: str, email: str):
        self.user_id = user_id
        self.name = name
        self.email = email


# ----------------------------------------------------------------------------
# 5. Transaction
# ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Transaction:

    transaction_id: str
    transaction_type: TransactionType
    source_account_id: Optional[str]
    destination_account_id: str
    amount: Decimal
    currency: Currency
    timestamp: datetime


# ----------------------------------------------------------------------------
# 6. Account
#
# Account owns its balance and protects every balance mutation.
#
# _credit() and _debit() are internal helpers.
# They must be called while holding the account lock.
# ----------------------------------------------------------------------------

class Account:

    def __init__(self, account_id: str, user: User, currency: Currency):
        self.account_id = account_id
        self.user = user
        self.currency = currency

        self.balance = Decimal("0.00")
        self.transactions: List[Transaction] = []

        self.lock = threading.Lock()

    def _credit(self, amount: Decimal):
        self.balance += amount

    def _debit(self, amount: Decimal):

        if self.balance < amount:
            raise InsufficientFundsException(
                f"Insufficient funds in account {self.account_id}."
            )

        self.balance -= amount

    def get_balance(self) -> Decimal:

        with self.lock:
            return self.balance


# ----------------------------------------------------------------------------
# 7. PaymentMethod (Strategy)
# ----------------------------------------------------------------------------

class PaymentMethod(ABC):

    def __init__(self, method_id: str, user: User):
        self.method_id = method_id
        self.user = user

    @abstractmethod
    def process_payment(self, amount: Decimal,
                        currency: Currency) -> bool:
        pass


class CreditCard(PaymentMethod):

    def __init__(self, method_id: str, user: User, card_number: str):
        super().__init__(method_id, user)
        self.card_number = card_number

    def process_payment(self, amount: Decimal,
                        currency: Currency) -> bool:

        print(
            f"Charged {amount} {currency.value} "
            f"to card ending {self.card_number[-4:]}."
        )

        return True


class BankAccount(PaymentMethod):

    def __init__(self, method_id: str, user: User,
                 account_number: str):
        super().__init__(method_id, user)
        self.account_number = account_number

    def process_payment(self, amount: Decimal,
                        currency: Currency) -> bool:

        print(
            f"Debited {amount} {currency.value} "
            f"from bank account ending {self.account_number[-4:]}."
        )

        return True


# ----------------------------------------------------------------------------
# 8. DigitalWallet (Facade)
#
# Coordinates users, accounts, payments and transactions.
# ----------------------------------------------------------------------------

class DigitalWallet:

    def __init__(self):

        self._users: Dict[str, User] = {}
        self._accounts: Dict[str, Account] = {}

        self._lock = threading.Lock()

    # ------------------------------------------------------------------------
    # User and Account Management
    # ------------------------------------------------------------------------

    def create_user(self, user: User):

        with self._lock:

            if user.user_id in self._users:
                raise ValueError("User already exists.")

            self._users[user.user_id] = user

    def create_account(self, account: Account):

        with self._lock:

            if account.user.user_id not in self._users:
                raise ValueError("User is not registered.")

            if account.account_id in self._accounts:
                raise ValueError("Account already exists.")

            self._accounts[account.account_id] = account

    def get_account(self, account_id: str) -> Optional[Account]:

        with self._lock:
            return self._accounts.get(account_id)

    def _validate_account(self, account: Account):

        with self._lock:

            if self._accounts.get(account.account_id) is not account:
                raise ValueError("Account is not registered.")

    # ------------------------------------------------------------------------
    # Add Funds
    # ------------------------------------------------------------------------

    def add_funds(self, account: Account,
                  payment_method: PaymentMethod,
                  amount: Decimal) -> bool:

        self._validate_amount(amount)
        self._validate_account(account)

        if payment_method.user.user_id != account.user.user_id:
            raise ValueError(
                "Payment method does not belong to account owner."
            )

        if not payment_method.process_payment(amount, account.currency):
            return False

        with account.lock:

            account._credit(amount)

            transaction = self._create_transaction(
                TransactionType.DEPOSIT,
                None,
                account.account_id,
                amount,
                account.currency
            )

            account.transactions.append(transaction)

        return True

    # ------------------------------------------------------------------------
    # Withdraw Funds
    # ------------------------------------------------------------------------

    def withdraw(self, account: Account, amount: Decimal):

        self._validate_amount(amount)
        self._validate_account(account)

        with account.lock:

            account._debit(amount)

            transaction = self._create_transaction(
                TransactionType.WITHDRAWAL,
                account.account_id,
                account.account_id,
                amount,
                account.currency
            )

            account.transactions.append(transaction)

    # ------------------------------------------------------------------------
    # Transfer Funds
    # ------------------------------------------------------------------------

    def transfer_funds(self, source: Account,
                       destination: Account,
                       amount: Decimal,
                       currency: Currency) -> Transaction:

        self._validate_amount(amount)

        self._validate_account(source)
        self._validate_account(destination)

        if source.account_id == destination.account_id:
            raise ValueError("Cannot transfer to the same account.")

        # Convert independently for the source and destination accounts.
        debit_amount = CurrencyConverter.convert(
            amount, currency, source.currency
        )

        credit_amount = CurrencyConverter.convert(
            amount, currency, destination.currency
        )

        # Always acquire locks in account-ID order to prevent deadlocks.
        first, second = sorted(
            (source, destination),
            key=lambda account: account.account_id
        )

        with first.lock:

            with second.lock:

                # Both accounts are locked before either balance changes.
                source._debit(debit_amount)
                destination._credit(credit_amount)

                transaction = self._create_transaction(
                    TransactionType.TRANSFER,
                    source.account_id,
                    destination.account_id,
                    amount,
                    currency
                )

                # Same transaction object is recorded in both accounts.
                source.transactions.append(transaction)
                destination.transactions.append(transaction)

                return transaction

    # ------------------------------------------------------------------------
    # Transaction History
    # ------------------------------------------------------------------------

    def get_transaction_history(self,
                                account: Account) -> List[Transaction]:

        self._validate_account(account)

        with account.lock:
            return account.transactions.copy()

    # ------------------------------------------------------------------------
    # Private Helpers
    # ------------------------------------------------------------------------

    @staticmethod
    def _validate_amount(amount: Decimal):

        if amount <= 0:
            raise ValueError("Amount must be positive.")

    @staticmethod
    def _create_transaction(transaction_type: TransactionType,
                             source_id: Optional[str],
                             destination_id: str,
                             amount: Decimal,
                             currency: Currency) -> Transaction:

        return Transaction(
            transaction_id="TXN" + uuid.uuid4().hex[:12].upper(),
            transaction_type=transaction_type,
            source_account_id=source_id,
            destination_account_id=destination_id,
            amount=amount,
            currency=currency,
            timestamp=datetime.now(timezone.utc)
        )


# ----------------------------------------------------------------------------
# 9. Demo
# ----------------------------------------------------------------------------

def main():

    wallet = DigitalWallet()

    john = User("U001", "John Doe", "john@email.com")
    jane = User("U002", "Jane Smith", "jane@email.com")

    wallet.create_user(john)
    wallet.create_user(jane)

    usd_account = Account("A001", john, Currency.USD)
    eur_account = Account("A002", jane, Currency.EUR)

    wallet.create_account(usd_account)
    wallet.create_account(eur_account)

    card = CreditCard("PM001", john, "4111111111111111")

    print("=== 1. Add Funds ===")

    wallet.add_funds(usd_account, card, Decimal("1000.00"))

    print("\n=== 2. Transfer Funds ===")

    wallet.transfer_funds(
        usd_account,
        eur_account,
        Decimal("100.00"),
        Currency.USD
    )

    print("USD Balance:", usd_account.get_balance())
    print("EUR Balance:", eur_account.get_balance())

    print("\n=== 3. Withdraw Funds ===")

    wallet.withdraw(usd_account, Decimal("50.00"))

    print("USD Balance:", usd_account.get_balance())

    print("\n=== 4. Transaction History ===")

    for transaction in wallet.get_transaction_history(usd_account):

        print(
            transaction.transaction_id,
            transaction.transaction_type.value,
            transaction.source_account_id,
            "->",
            transaction.destination_account_id,
            transaction.amount,
            transaction.currency.value
        )


if __name__ == "__main__":
    main()