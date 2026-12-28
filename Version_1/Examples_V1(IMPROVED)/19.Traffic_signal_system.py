
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, List, Optional


# ----------------------------------------------------------------------------
# 1. Direction and Timing Configuration
# ----------------------------------------------------------------------------

class Direction(Enum):
    NORTH = "NORTH"
    EAST = "EAST"
    SOUTH = "SOUTH"
    WEST = "WEST"


GREEN_DURATION = 3
YELLOW_DURATION = 2
ALL_RED_DURATION = 3


# ----------------------------------------------------------------------------
# 2. Traffic Light State Pattern
# ----------------------------------------------------------------------------

class TrafficLightState(ABC):

    @property
    @abstractmethod
    def color(self) -> str:
        pass

    @abstractmethod
    def next_state(self, light: TrafficLight) -> None:
        pass


class RedState(TrafficLightState):

    @property
    def color(self) -> str:
        return "RED"

    def next_state(self, light: TrafficLight) -> None:
        light.set_state(GreenState())


class GreenState(TrafficLightState):

    @property
    def color(self) -> str:
        return "GREEN"

    def next_state(self, light: TrafficLight) -> None:
        light.set_state(YellowState())


class YellowState(TrafficLightState):

    @property
    def color(self) -> str:
        return "YELLOW"

    def next_state(self, light: TrafficLight) -> None:
        light.set_state(RedState())


# ----------------------------------------------------------------------------
# 3. Traffic Observer
# ----------------------------------------------------------------------------

class TrafficObserver(ABC):

    @abstractmethod
    def update(self, intersection_id: int,
               direction: Direction, color: str) -> None:
        pass


class CentralMonitor(TrafficObserver):

    def update(self, intersection_id: int,
               direction: Direction, color: str) -> None:

        print(
            f"[MONITOR] Intersection {intersection_id}: "
            f"{direction.value} -> {color}"
        )


# ----------------------------------------------------------------------------
# 4. Traffic Light
# ----------------------------------------------------------------------------

class TrafficLight:

    def __init__(
        self,
        intersection_id: int,
        direction: Direction,
        observers: Optional[List[TrafficObserver]] = None
    ):
        self.intersection_id = intersection_id
        self.direction = direction
        self.observers = observers if observers is not None else []

        # Every traffic light starts RED.
        self._current_state: TrafficLightState = RedState()

    @property
    def color(self) -> str:
        return self._current_state.color

    def add_observer(self, observer: TrafficObserver) -> None:
        self.observers.append(observer)

    def set_state(self, state: TrafficLightState) -> None:
        self._current_state = state
        self.notify()

    def next_state(self) -> None:
        self._current_state.next_state(self)

    def notify(self) -> None:
        for observer in self.observers:
            observer.update(
                self.intersection_id,
                self.direction,
                self.color
            )


# ----------------------------------------------------------------------------
# 5. Intersection Controller
# ----------------------------------------------------------------------------

class IntersectionController:

    def __init__(
        self,
        intersection_id: int,
        observers: Optional[List[TrafficObserver]] = None
    ):
        self.intersection_id = intersection_id

        observers = observers if observers is not None else []

        # One traffic light for each direction.
        self.lights: Dict[Direction, TrafficLight] = {
            direction: TrafficLight(
                intersection_id,
                direction,
                observers
            )
            for direction in Direction
        }

        self._directions = list(Direction)
        self._active_direction: Optional[Direction] = None

        # Index of the next direction in the normal cycle.
        self._next_index = 0

        self._pending_emergency: Optional[Direction] = None
        self._started = False

    def start(self) -> None:
        if self._started:
            return

        self._started = True

        # Start with NORTH.
        self._activate_direction(Direction.NORTH)

        # NORTH is already active, so the next normal direction is EAST.
        self._next_index = 1

    def request_emergency(self, direction: Direction) -> None:
        # The emergency request is handled after the current phase.
        self._pending_emergency = direction

    def run_next_phase(self) -> None:
        if not self._started:
            raise RuntimeError("Intersection has not been started.")

        if self._active_direction is None:
            return

        # Complete the currently active GREEN phase.
        light = self.lights[self._active_direction]

        time.sleep(GREEN_DURATION)
        light.next_state()  # GREEN -> YELLOW

        time.sleep(YELLOW_DURATION)
        light.next_state()  # YELLOW -> RED

        # Keep every direction RED before activating the next one.
        time.sleep(ALL_RED_DURATION)

        next_direction = self._get_next_direction()
        self._activate_direction(next_direction)

    def _get_next_direction(self) -> Direction:

        # Emergency requests take priority over the normal cycle.
        if self._pending_emergency is not None:
            emergency_direction = self._pending_emergency
            self._pending_emergency = None

            # Resume the normal cycle after the emergency direction.
            emergency_index = self._directions.index(emergency_direction)
            self._next_index = (emergency_index + 1) % len(self._directions)

            return emergency_direction

        # Continue the normal NORTH -> EAST -> SOUTH -> WEST cycle.
        direction = self._directions[self._next_index]

        self._next_index = (
            self._next_index + 1
        ) % len(self._directions)

        return direction

    def _activate_direction(self, direction: Direction) -> None:

        # Ensure all other directions remain RED.
        for current_direction, light in self.lights.items():

            if current_direction != direction and light.color != "RED":
                light.set_state(RedState())

        # Activate the selected direction.
        selected_light = self.lights[direction]

        if selected_light.color == "RED":
            selected_light.next_state()  # RED -> GREEN

        self._active_direction = direction

    def stop(self) -> None:

        # Bring all lights to RED.
        for light in self.lights.values():
            if light.color != "RED":
                light.set_state(RedState())

        self._active_direction = None
        self._started = False


# ----------------------------------------------------------------------------
# 6. Traffic Control System (Facade)
# ----------------------------------------------------------------------------

class TrafficControlSystem:

    def __init__(self):
        self.intersections: Dict[int, IntersectionController] = {}

    def add_intersection(
        self,
        intersection_id: int,
        observers: Optional[List[TrafficObserver]] = None
    ) -> None:

        if intersection_id in self.intersections:
            raise ValueError("Intersection already exists.")

        self.intersections[intersection_id] = IntersectionController(
            intersection_id,
            observers
        )

    def start_intersection(self, intersection_id: int) -> None:
        self.intersections[intersection_id].start()

    def run_next_phase(self, intersection_id: int) -> None:
        self.intersections[intersection_id].run_next_phase()

    def request_emergency(
        self,
        intersection_id: int,
        direction: Direction
    ) -> None:

        self.intersections[intersection_id].request_emergency(direction)

    def stop_intersection(self, intersection_id: int) -> None:
        self.intersections[intersection_id].stop()


# ----------------------------------------------------------------------------
# 7. Demo
# ----------------------------------------------------------------------------

if __name__ == "__main__":

    monitor = CentralMonitor()

    system = TrafficControlSystem()

    system.add_intersection(1, [monitor])

    # Start with NORTH.
    system.start_intersection(1)

    # Normal cycle: NORTH -> EAST -> SOUTH -> WEST.
    system.run_next_phase(1)
    system.run_next_phase(1)
    system.run_next_phase(1)

    # Request emergency access for EAST.
    system.request_emergency(1, Direction.EAST)

    # Finish the current phase and activate EAST.
    system.run_next_phase(1)

    # Continue the normal cycle after EAST.
    system.run_next_phase(1)

    system.stop_intersection(1)
