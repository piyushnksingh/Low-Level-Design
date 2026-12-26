
from abc import abstractmethod, ABC
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict


# ----------------------------------------------------------------------------
# 1. Direction and RequestSource
# ----------------------------------------------------------------------------

class Direction(Enum):
    UP = "UP"
    DOWN = "DOWN"
    IDLE = "IDLE"


class RequestSource(Enum):
    INTERNAL = "INTERNAL"
    EXTERNAL = "EXTERNAL"


# ----------------------------------------------------------------------------
# 2. Request
# ----------------------------------------------------------------------------

@dataclass
class Request:
    source_floor: int
    target_floor: Optional[int]
    direction: Direction
    source: RequestSource

    @property
    def scheduled_floor(self):
        # External request -> Pickup floor
        # Internal request -> Destination floor
        if self.source == RequestSource.EXTERNAL:
            return self.source_floor

        return self.target_floor


# ----------------------------------------------------------------------------
# 3. ElevatorObserver and Display
# ----------------------------------------------------------------------------

class ElevatorObserver(ABC):

    @abstractmethod
    def update(self, elevator):
        pass


class Display(ElevatorObserver):

    def update(self, elevator):
        print(
            f"[DISPLAY] Elevator {elevator.id} | "
            f"Floor: {elevator.current_floor} | "
            f"Direction: {elevator.direction.value}"
        )


# ----------------------------------------------------------------------------
# 4. ElevatorState - Abstract State Interface
# ----------------------------------------------------------------------------

class ElevatorState(ABC):

    @abstractmethod
    def move(self, elevator):
        pass

    @abstractmethod
    def add_request(self, elevator, request):
        pass

    @abstractmethod
    def get_direction(self) -> Direction:
        pass

    @abstractmethod
    def get_state_name(self):
        pass


# ----------------------------------------------------------------------------
# 5. IdleState
# ----------------------------------------------------------------------------

class IdleState(ElevatorState):

    def move(self, elevator):
        if elevator.has_up_requests():
            print(f"Elevator {elevator.id} starting to move UP")
            return elevator.moving_up_state

        elif elevator.has_down_requests():
            print(f"Elevator {elevator.id} starting to move DOWN")
            return elevator.moving_down_state

        return elevator.idle_state

    def add_request(self, elevator, request):
        floor = request.scheduled_floor

        elevator.add_request_by_position(floor)

        if floor > elevator.current_floor:
            return elevator.moving_up_state

        elif floor < elevator.current_floor:
            return elevator.moving_down_state

        return elevator.idle_state

    def get_direction(self):
        return Direction.IDLE

    def get_state_name(self):
        return "IDLE"


# ----------------------------------------------------------------------------
# 6. MovingUpState
# ----------------------------------------------------------------------------

class MovingUpState(ElevatorState):

    def move(self, elevator):
        next_floor = elevator.peek_next_up_floor()

        if next_floor is None:
            return elevator.idle_state

        elevator.move_one_floor(Direction.UP)

        if elevator.current_floor == next_floor:
            print(
                f"Elevator {elevator.id} stopped at floor {next_floor}"
            )
            elevator.remove_up_request(next_floor)

        if not elevator.has_up_requests():
            return elevator.idle_state

        return elevator.moving_up_state

    def add_request(self, elevator, request):
        elevator.add_request_by_position(request.scheduled_floor)
        return elevator.moving_up_state

    def get_direction(self):
        return Direction.UP

    def get_state_name(self):
        return "MOVING_UP"


# ----------------------------------------------------------------------------
# 7. MovingDownState
# ----------------------------------------------------------------------------

class MovingDownState(ElevatorState):

    def move(self, elevator):
        next_floor = elevator.peek_next_down_floor()

        if next_floor is None:
            return elevator.idle_state

        elevator.move_one_floor(Direction.DOWN)

        if elevator.current_floor == next_floor:
            print(
                f"Elevator {elevator.id} stopped at floor {next_floor}"
            )
            elevator.remove_down_request(next_floor)

        if not elevator.has_down_requests():
            return elevator.idle_state

        return elevator.moving_down_state

    def add_request(self, elevator, request):
        elevator.add_request_by_position(request.scheduled_floor)
        return elevator.moving_down_state

    def get_direction(self):
        return Direction.DOWN

    def get_state_name(self):
        return "MOVING_DOWN"


# ----------------------------------------------------------------------------
# 8. ElevatorSelectionStrategy
# ----------------------------------------------------------------------------

class ElevatorSelectionStrategy(ABC):

    @abstractmethod
    def select_elevator(
        self,
        elevators: List['Elevator'],
        request: Request
    ) -> Optional['Elevator']:
        pass


# ----------------------------------------------------------------------------
# 9. NearestElevatorSelectionStrategy
# ----------------------------------------------------------------------------

class NearestElevatorSelectionStrategy(ElevatorSelectionStrategy):

    # Elevator Selection Strategy:
    #
    # Priority:
    #   0 -> IDLE elevator.
    #   1 -> Moving in requested direction and can pick up passenger.
    #   2 -> Opposite direction or already passed pickup floor.
    #
    # Distance:
    #   Distance between elevator's current floor and source floor.
    #
    # Selection:
    #   Lowest priority wins.
    #   Distance breaks ties.

    def select_elevator(
        self,
        elevators: List['Elevator'],
        request: Request
    ) -> Optional['Elevator']:

        if not elevators:
            return None

        def score(elevator):
            direction = elevator.direction
            current = elevator.current_floor
            source = request.source_floor

            if direction == Direction.IDLE:
                priority = 0

            elif direction == request.direction:

                on_the_way = (
                    direction == Direction.UP and current <= source
                ) or (
                    direction == Direction.DOWN and current >= source
                )

                priority = 1 if on_the_way else 2

            else:
                priority = 2

            distance = abs(current - source)

            return priority, distance

        return min(elevators, key=score)


# ----------------------------------------------------------------------------
# 10. Elevator - Context Class
# ----------------------------------------------------------------------------

class Elevator:

    def __init__(
        self,
        elevator_id: int,
        min_floor: int,
        max_floor: int
    ):
        self.id = elevator_id
        self.min_floor = min_floor
        self.max_floor = max_floor

        self.current_floor = min_floor

        self.up_requests = set()
        self.down_requests = set()

        # Create state objects
        self.idle_state = IdleState()
        self.moving_up_state = MovingUpState()
        self.moving_down_state = MovingDownState()

        # Initial state
        self._current_state = self.idle_state

        # Observers
        self.observers = []

    # ---- State Pattern ----

    def set_state(self, state: ElevatorState):
        if self._current_state != state:
            self._current_state = state
            self.notify_observers()

    def move(self):
        next_state = self._current_state.move(self)
        self.set_state(next_state)

    def add_request(self, request: Request):
        print(
            f"Elevator {self.id} processing "
            f"{request.source.value} request | "
            f"Source: {request.source_floor} | "
            f"Target: {request.target_floor}"
        )

        next_state = self._current_state.add_request(
            self, request
        )

        self.set_state(next_state)

    @property
    def direction(self):
        return self._current_state.get_direction()

    # ---- Observer Pattern ----

    def add_observer(self, observer):
        self.observers.append(observer)
        observer.update(self)

    def notify_observers(self):
        for observer in self.observers:
            observer.update(self)

    # ---- Request Handling ----

    def add_request_by_position(self, floor: int):

        if floor is None:
            return

        if floor > self.current_floor:
            self.up_requests.add(floor)

        elif floor < self.current_floor:
            self.down_requests.add(floor)

        else:
            print(
                f"Elevator {self.id} is already at floor {floor}"
            )

    def has_up_requests(self):
        return bool(self.up_requests)

    def has_down_requests(self):
        return bool(self.down_requests)

    def peek_next_up_floor(self):
        return min(self.up_requests) if self.up_requests else None

    def peek_next_down_floor(self):
        return max(self.down_requests) if self.down_requests else None

    def remove_up_request(self, floor: int):
        self.up_requests.discard(floor)

    def remove_down_request(self, floor: int):
        self.down_requests.discard(floor)

    # ---- Movement ----

    def move_one_floor(self, direction: Direction):

        if direction == Direction.UP:
            if self.current_floor < self.max_floor:
                self.current_floor += 1

        elif direction == Direction.DOWN:
            if self.current_floor > self.min_floor:
                self.current_floor -= 1

        self.notify_observers()


# ----------------------------------------------------------------------------
# 11. ElevatorSystem - Facade
# ----------------------------------------------------------------------------

class ElevatorSystem:

    def __init__(
        self,
        num_elevators: int,
        min_floor: int,
        max_floor: int,
        selection_strategy: ElevatorSelectionStrategy
    ):
        self.min_floor = min_floor
        self.max_floor = max_floor

        self.selection_strategy = selection_strategy

        self.elevators: Dict[int, Elevator] = {}

        display = Display()

        for elevator_id in range(1, num_elevators + 1):

            elevator = Elevator(
                elevator_id,
                min_floor,
                max_floor
            )

            elevator.add_observer(display)

            self.elevators[elevator_id] = elevator

    # ---- External Request: Hall Button ----

    def request_elevator(
        self,
        floor: int,
        direction: Direction
    ):

        if not self._is_valid_floor(floor):
            print("Invalid floor.")
            return

        if direction == Direction.IDLE:
            print("External request must specify UP or DOWN.")
            return

        # At the top floor, UP is invalid.
        if direction == Direction.UP and floor == self.max_floor:
            print("Cannot request UP from top floor.")
            return

        # At the bottom floor, DOWN is invalid.
        if direction == Direction.DOWN and floor == self.min_floor:
            print("Cannot request DOWN from bottom floor.")
            return

        request = Request(
            source_floor=floor,
            target_floor=None,
            direction=direction,
            source=RequestSource.EXTERNAL
        )

        elevator = self.selection_strategy.select_elevator(
            list(self.elevators.values()),
            request
        )

        if elevator:
            elevator.add_request(request)

    # ---- Internal Request: Cabin Button ----

    def select_floor(
        self,
        elevator_id: int,
        destination_floor: int
    ):

        if not self._is_valid_floor(destination_floor):
            print("Invalid destination floor.")
            return

        elevator = self.elevators.get(elevator_id)

        if elevator is None:
            print("Invalid elevator ID.")
            return

        if destination_floor == elevator.current_floor:
            print("Elevator is already at the requested floor.")
            return

        request = Request(
            source_floor=elevator.current_floor,
            target_floor=destination_floor,
            direction=Direction.IDLE,
            source=RequestSource.INTERNAL
        )

        elevator.add_request(request)

    # ---- Simulation ----

    def step(self):
        for elevator in self.elevators.values():
            elevator.move()

    def run_simulation(self, steps: int):
        for _ in range(steps):
            self.step()

    # ---- Validation ----

    def _is_valid_floor(self, floor: int) -> bool:
        return self.min_floor <= floor <= self.max_floor


# ----------------------------------------------------------------------------
# 12. Demo
# ----------------------------------------------------------------------------

def main():

    system = ElevatorSystem(
        num_elevators=2,
        min_floor=1,
        max_floor=10,
        selection_strategy=NearestElevatorSelectionStrategy()
    )

    print("\n--- Elevator System Started ---\n")

    # External request: User at floor 5 wants to go UP
    system.request_elevator(5, Direction.UP)

    # Internal request: Passenger selects floor 10
    system.select_floor(1, 10)

    # External request: User at floor 3 wants to go DOWN
    system.request_elevator(3, Direction.DOWN)

    # Internal request: Passenger selects floor 1
    system.select_floor(2, 1)

    print("\n--- Running Simulation ---\n")

    system.run_simulation(steps=12)

    print("\n--- Simulation End ---")


if __name__ == "__main__":
    main()
