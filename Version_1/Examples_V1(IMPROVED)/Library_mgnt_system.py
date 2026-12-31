from abc import ABC, abstractmethod
from collections import deque
from datetime import datetime, timedelta, date
from enum import Enum
from threading import Lock
from typing import List

class LibraryConfig:
    LOAN_DURATION_DAYS = 14
    MAX_LOANS_PER_MEMBER = 3

class ItemType(Enum):
    BOOK = "BOOK"
    MAGAZINE = "MAGAZINE"
    
class Member:
    def __init__(self, member_id: str, name: str, contact: str):
        self.member_id = member_id
        self.name = name
        self.contact = contact

        self.loans = []  # Currently borrowed items
        self.history = []  # Previously completed loans

        self._lock = Lock()

    def try_add_loan(self, loan) -> bool:
        # Enforce the maximum borrowing limit.
        with self._lock:
            if len(self.loans) >= LibraryConfig.MAX_LOANS_PER_MEMBER:
                return False

            self.loans.append(loan)
            return True

    def complete_loan(self, loan):
        # Move a returned item from active loans to history.
        with self._lock:
            if loan in self.loans:
                self.loans.remove(loan)
                self.history.append(loan)

    def update(self, item: LibraryItem):
        # Observer callback: called when a held item becomes available.
        print(
            f"Notification to {self.name}: "
            f"'{item.title}' is now available."
        )

class LibraryItem(ABC):
    """
    Represents a catalogue item, not a physical copy.

    Example:
    One book title can have multiple physical copies.
    Holds are maintained at the item level.
    """
    def __init__(self, item_id: str, title: str):
        self.item_id = item_id
        self.title = title

        self.copies = []  # Physical copies of this item
        self.holds = deque()  # FIFO queue of members waiting for this item

        self._lock = Lock()

    def add_copy(self, copy):
        with self._lock:
            self.copies.append(copy)

    def available_copy_count(self) -> int:
        # Count physical copies that are currently available.
        return sum(1 for copy in self.copies if copy.is_available())

    def place_hold(self, member) -> bool:
        # A hold is allowed only when no copy is currently available.
        with self._lock:
            if self.available_copy_count() > 0:
                return False

            # Avoid duplicate holds by the same member.
            if member in self.holds:
                return False

            self.holds.append(member)
            return True

    def notify_next_member(self):
        # Notify the member at the front of the hold queue.
        with self._lock:
            if self.holds:
                member = self.holds[0]
                member.update(self)

    @abstractmethod
    def get_author_or_publisher(self) -> str:
        # Subclasses provide their own searchable metadata.
        pass

class Book(LibraryItem):
    def __init__(self, item_id: str, title: str, author: str):
        super().__init__(item_id, title)
        self.author = author

    def get_author_or_publisher(self) -> str:
        return self.author

class Magazine(LibraryItem):
    def __init__(self, item_id: str, title: str, publisher: str):
        super().__init__(item_id, title)
        self.publisher = publisher

    def get_author_or_publisher(self) -> str:
        return self.publisher

class ItemState(ABC):
    @abstractmethod
    def checkout(self, copy: ItemCopy, member: Member) -> bool:
        pass
    
    @abstractmethod
    def return_item(self, copy: ItemCopy) -> bool:
        pass
    
    @abstractmethod
    def get_state_name(self) -> str:
        pass
    
class AvailableState(ItemState):
    """A copy is available and can be checked out."""

    def checkout(self, copy, member) -> bool:
        item = copy.item

        # Synchronize access to the item's hold queue.
        with item._lock:

            # If members are waiting, only the first member can borrow it.
            if item.holds and item.holds[0] != member:
                return False

            if not copy.start_loan(member):
                return False

            # Remove the member from the queue after successful checkout.
            if item.holds and item.holds[0] == member:
                item.holds.popleft()

            copy.set_state(CHECKED_OUT)
            return True

    def return_item(self, copy) -> bool:
        # An available copy cannot be returned.
        return False

    def get_state_name(self) -> str:
        return "AVAILABLE"

class CheckedOutState(ItemState):
    """A copy is currently borrowed by a member."""

    def checkout(self, copy, member) -> bool:
        # A borrowed copy cannot be checked out again.
        return False

    def return_item(self, copy) -> bool:
        if not copy.end_loan():
            return False

        item = copy.item

        # Decide whether the returned copy should be reserved for a member.
        with item._lock:
            if item.holds:
                copy.set_state(ON_HOLD)

                # Notify the first member waiting in the queue.
                member = item.holds[0]
                member.update(item)
            else:
                copy.set_state(AVAILABLE)

        return True

    def get_state_name(self) -> str:
        return "CHECKED_OUT"
    
class OnHoldState(ItemState):
    """A returned copy is reserved for the next waiting member."""

    def checkout(self, copy, member) -> bool:
        item = copy.item

        with item._lock:

            # Only the first member in the FIFO queue can collect this copy.
            if not item.holds or item.holds[0] != member:
                return False

            if not copy.start_loan(member):
                return False

            # Remove the member after successful checkout.
            item.holds.popleft()

            copy.set_state(CHECKED_OUT)
            return True

    def return_item(self, copy) -> bool:
        # A copy on hold has not yet been borrowed.
        return False

    def get_state_name(self) -> str:
        return "ON_HOLD"
    
# Shared stateless state objects.
AVAILABLE = AvailableState()
CHECKED_OUT = CheckedOutState()
ON_HOLD = OnHoldState()

class ItemCopy:
    """Represents one physical copy of a catalogue item.(can be book ot magazine)"""
    def __init__(self, copy_id: str, item: LibraryItem):
        self.copy_id = copy_id
        self.item = item

        self.current_loan = None
        self._state = AVAILABLE

        self._lock = Lock()

    def set_state(self, state: ItemState):
        # State changes are delegated to the concrete state objects.
        self._state = state

    def is_available(self) -> bool:
        return self._state == AVAILABLE

    def get_state_name(self) -> str:
        return self._state.get_state_name()

    def start_loan(self, member) -> bool:
        # Create the borrowing record and register it with the member.
        if self.current_loan is not None:
            return False

        loan = Loan(self, member)

        if not member.try_add_loan(loan):
            return False

        self.current_loan = loan
        return True
    
    def end_loan(self) -> bool:
        # Complete the active loan when the copy is returned.
        if self.current_loan is None:
            return False

        loan = self.current_loan
        loan.return_date = date.today()

        loan.member.complete_loan(loan)
        self.current_loan = None

        return True

    def checkout(self, member) -> bool:
        # Delegate checkout behaviour to the current state.
        with self._lock:
            return self._state.checkout(self, member)

    def return_item(self) -> bool:
        # Delegate return behaviour to the current state.
        with self._lock:
            return self._state.return_item(self)
    
class Loan:
    def __init__(self, copy: ItemCopy, member: Member):
        self.copy = copy
        self.member = member

        self.checkout_date = datetime.today()
        self.due_date = self.checkout_date + timedelta(days=LibraryConfig.LOAN_DURATION_DAYS)
        self.return_date = None

    def is_overdue(self) -> bool:
        return self.return_date is None and self.due_date < date.today()

class HoldObserver(ABC):
    """ Defines the notification contract. """
    @abstractmethod
    def update(self, item):
        pass

class SearchStrategy(ABC):
    @abstractmethod
    def search(self, items: List[LibraryItem], query: str):
        pass
    
class SearchByTitleStrategy(SearchStrategy):
    def search(self, items: List[LibraryItem], query: str):
        query = query.lower()

        return [
            item for item in items
            if query in item.title.lower()
        ]
    
class SearchByAuthorStrategy(SearchStrategy):
    def search(self, items: List[LibraryItem], query: str):
        query = query.lower()

        return [
            item for item in items
            if query in item.get_author_or_publisher().lower()
        ]

class LibraryManagementSystem:
    """
    Main entry point for library operations.

    It maintains the catalogue and delegates operations
    to the appropriate domain objects.
    """

    def __init__(self):
        self._catalog = {}    # item_id -> LibraryItem
        self._copies = {}     # copy_id -> ItemCopy
        self._members = {}    # member_id -> Member

        self._lock = Lock()

    def add_item(self, item: LibraryItem, number_of_copies: int):
        # Register an item and create its physical copies.
        with self._lock:
            if item.item_id in self._catalog:
                return False

            self._catalog[item.item_id] = item

            for i in range(1, number_of_copies + 1):
                copy_id = f"{item.item_id}-{i}"

                copy = ItemCopy(copy_id, item)

                item.add_copy(copy)
                self._copies[copy_id] = copy

            return True

    def add_member(self, member: Member):
        with self._lock:
            if member.member_id in self._members:
                return False

            self._members[member.member_id] = member
            return True

    def checkout(self, copy_id: str, member_id: str) -> bool:
        # Resolve IDs and delegate checkout to the physical copy.
        with self._lock:
            copy = self._copies.get(copy_id)
            member = self._members.get(member_id)

        if not copy or not member:
            return False

        return copy.checkout(member)

    def return_item(self, copy_id: str) -> bool:
        # Resolve the copy and delegate its return operation.
        with self._lock:
            copy = self._copies.get(copy_id)

        if not copy:
            return False

        return copy.return_item()

    def place_hold(self, item_id: str, member_id: str) -> bool:
        # Holds are placed against a catalogue item, not a physical copy.
        with self._lock:
            item = self._catalog.get(item_id)
            member = self._members.get(member_id)

        if not item or not member:
            return False

        return item.place_hold(member)

    def search(self, strategy: SearchStrategy, query: str):
        # Search behaviour can change without modifying this class.
        with self._lock:
            items = list(self._catalog.values())

        return strategy.search(items, query)

def main():
    library = LibraryManagementSystem()

    # Create catalogue items.
    book = Book("B001", "The Hobbit", "J.R.R. Tolkien")
    magazine = Magazine("M001", "National Geographic", "NatGeo")

    # Register items and create physical copies.
    library.add_item(book, 2)
    library.add_item(magazine, 1)

    # Register members.
    alice = Member("U001", "Alice", "alice@example.com")
    bob = Member("U002", "Bob", "bob@example.com")
    charlie = Member("U003", "Charlie", "charlie@example.com")

    library.add_member(alice)
    library.add_member(bob)
    library.add_member(charlie)

    # Search by title.
    title_strategy = SearchByTitleStrategy()
    results = library.search(title_strategy, "hobbit")

    print("\nSearch by title:")
    for item in results:
        print(item.title)

    # Alice checks out the first physical copy.
    print("\nAlice checks out a copy:")
    print(library.checkout("B001-1", "U001"))

    # Bob and Charlie place holds when no copies are available.
    # Here, the second copy is still available, so these holds are rejected.
    print("\nBob places a hold:")
    print(library.place_hold("B001", "U002"))

    # Alice checks out the second copy.
    print("\nAlice checks out the second copy:")
    print(library.checkout("B001-2", "U001"))

    # Now all copies are borrowed, so holds can be placed.
    print("\nBob places a hold:")
    print(library.place_hold("B001", "U002"))

    print("\nCharlie places a hold:")
    print(library.place_hold("B001", "U003"))

    # Alice returns one copy.
    # Bob is notified because he is first in the hold queue.
    print("\nAlice returns the first copy:")
    print(library.return_item("B001-1"))

    # Bob can collect the copy reserved for him.
    print("\nBob checks out the returned copy:")
    print(library.checkout("B001-1", "U002"))

    # Search by author.
    author_strategy = SearchByAuthorStrategy()
    results = library.search(author_strategy, "tolkien")

    print("\nSearch by author:")
    for item in results:
        print(item.title)


if __name__ == "__main__":
    main()