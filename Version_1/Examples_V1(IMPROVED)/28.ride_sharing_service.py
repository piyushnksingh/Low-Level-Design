
import math
import threading
import uuid
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, List, Optional, Set


# ============================================================
# 1. ENUMS
# ============================================================

class RideType(Enum):
    SEDAN = "SEDAN"
    SUV = "SUV"
    AUTO = "AUTO"


class TripStatus(Enum):
    REQUESTED = "REQUESTED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class DriverStatus(Enum):
    OFFLINE = "OFFLINE"
    ONLINE = "ONLINE"
    IN_TRIP = "IN_TRIP"


class PaymentStatus(Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


# ============================================================
# 2. EXCEPTIONS
# ============================================================

class NoDriversAvailableException(Exception):
    pass


class TripNotAvailableException(Exception):
    pass


class InvalidTripOperationException(Exception):
    pass


# ============================================================
# 3. LOCATION AND VEHICLE
# ============================================================

class Location:

    EARTH_RADIUS_KM = 6371.0

    def __init__(self, latitude: float, longitude: float):
        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude")
        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude")

        self.latitude = latitude
        self.longitude = longitude

    def distance_to(self, other: "Location") -> float:
        lat1 = math.radians(self.latitude)
        lat2 = math.radians(other.latitude)

        d_lat = lat2 - lat1
        d_lon = math.radians(other.longitude - self.longitude)

        a = (
            math.sin(d_lat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2)
            * math.sin(d_lon / 2) ** 2
        )

        return 2 * self.EARTH_RADIUS_KM * math.asin(
            math.sqrt(a)
        )


class Vehicle:

    def __init__(
        self,
        license_number: str,
        model: str,
        ride_type: RideType
    ):
        self.license_number = license_number
        self.model = model
        self.ride_type = ride_type


# ============================================================
# 4. PAYMENT STRATEGY
# ============================================================

class PaymentMethod(ABC):

    @abstractmethod
    def charge(self, amount: float) -> bool:
        pass


class CardPayment(PaymentMethod):

    def __init__(self, last_four_digits: str):
        self.last_four_digits = last_four_digits

    def charge(self, amount: float) -> bool:
        print(f"Charged ${amount:.2f} to card")
        return True


class WalletPayment(PaymentMethod):

    def __init__(self, balance: float):
        self.balance = balance
        self.lock = threading.Lock()

    def charge(self, amount: float) -> bool:
        with self.lock:
            if self.balance < amount:
                return False

            self.balance -= amount
            return True


class Payment:

    def __init__(
        self,
        trip_id: str,
        amount: float,
        status: PaymentStatus
    ):
        self.id = "PAY" + uuid.uuid4().hex[:8].upper()
        self.trip_id = trip_id
        self.amount = amount
        self.status = status


# ============================================================
# 5. USERS
# ============================================================

class User:

    def __init__(self, name: str, contact: str):
        self.id = "USR" + uuid.uuid4().hex[:6].upper()
        self.name = name
        self.contact = contact
        self.trip_history: List["Trip"] = []

    def add_trip_to_history(self, trip: "Trip") -> None:
        self.trip_history.append(trip)


class Rider(User):

    def __init__(
        self,
        name: str,
        contact: str,
        payment_method: PaymentMethod
    ):
        super().__init__(name, contact)
        self.payment_method = payment_method


class Driver(User):

    def __init__(
        self,
        name: str,
        contact: str,
        vehicle: Vehicle,
        location: Location
    ):
        super().__init__(name, contact)

        self.vehicle = vehicle
        self.current_location = location
        self.status = DriverStatus.OFFLINE
        self.earnings = 0.0

    def go_online(self) -> None:
        if self.status == DriverStatus.IN_TRIP:
            raise InvalidTripOperationException(
                "Driver is currently on a trip"
            )
        self.status = DriverStatus.ONLINE

    def go_offline(self) -> None:
        if self.status == DriverStatus.IN_TRIP:
            raise InvalidTripOperationException(
                "Cannot go offline during a trip"
            )
        self.status = DriverStatus.OFFLINE


# ============================================================
# 6. TRIP - STATE MANAGEMENT
# ============================================================

class Trip:

    VALID_TRANSITIONS = {
        TripStatus.REQUESTED: {
            TripStatus.ASSIGNED,
            TripStatus.CANCELLED
        },
        TripStatus.ASSIGNED: {
            TripStatus.IN_PROGRESS,
            TripStatus.CANCELLED
        },
        TripStatus.IN_PROGRESS: {
            TripStatus.COMPLETED
        },
        TripStatus.COMPLETED: set(),
        TripStatus.CANCELLED: set()
    }

    def __init__(
        self,
        rider: Rider,
        pickup: Location,
        dropoff: Location,
        ride_type: RideType,
        fare: float
    ):
        self.id = "TRP" + uuid.uuid4().hex[:6].upper()

        self.rider = rider
        self.driver: Optional[Driver] = None

        self.pickup_location = pickup
        self.dropoff_location = dropoff
        self.ride_type = ride_type

        self.fare = fare
        self.status = TripStatus.REQUESTED

        self.payment: Optional[Payment] = None

        # Drivers who have received this ride offer.
        self.offered_driver_ids: Set[str] = set()

    def transition_to(self, new_status: TripStatus) -> None:
        if new_status not in self.VALID_TRANSITIONS[self.status]:
            raise InvalidTripOperationException(
                f"Cannot transition from {self.status.value} "
                f"to {new_status.value}"
            )

        self.status = new_status

    def assign_driver(self, driver: Driver) -> None:
        self.transition_to(TripStatus.ASSIGNED)
        self.driver = driver

    def start(self) -> None:
        self.transition_to(TripStatus.IN_PROGRESS)

    def complete(self) -> None:
        self.transition_to(TripStatus.COMPLETED)

    def cancel(self) -> None:
        self.transition_to(TripStatus.CANCELLED)

    def is_active(self) -> bool:
        return self.status in {
            TripStatus.REQUESTED,
            TripStatus.ASSIGNED,
            TripStatus.IN_PROGRESS
        }


# ============================================================
# 7. DRIVER MATCHING STRATEGY
# ============================================================

class DriverMatchingStrategy(ABC):

    @abstractmethod
    def find_drivers(
        self,
        drivers: List[Driver],
        pickup: Location,
        ride_type: RideType
    ) -> List[Driver]:
        pass


class NearestDriverMatchingStrategy(DriverMatchingStrategy):

    MAX_DISTANCE_KM = 5.0

    def find_drivers(
        self,
        drivers: List[Driver],
        pickup: Location,
        ride_type: RideType
    ) -> List[Driver]:

        available = [
            driver for driver in drivers
            if driver.status == DriverStatus.ONLINE
            and driver.vehicle.ride_type == ride_type
            and driver.current_location.distance_to(pickup)
                <= self.MAX_DISTANCE_KM
        ]

        return sorted(
            available,
            key=lambda driver:
                driver.current_location.distance_to(pickup)
        )


# ============================================================
# 8. PRICING STRATEGY + DECORATOR
# ============================================================

class PricingStrategy(ABC):

    @abstractmethod
    def calculate_fare(
        self,
        pickup: Location,
        dropoff: Location,
        ride_type: RideType
    ) -> float:
        pass


class VehicleBasedPricingStrategy(PricingStrategy):

    BASE_FARE = 2.5

    RATE_PER_KM = {
        RideType.SEDAN: 1.5,
        RideType.SUV: 2.0,
        RideType.AUTO: 1.0
    }

    def calculate_fare(
        self,
        pickup: Location,
        dropoff: Location,
        ride_type: RideType
    ) -> float:

        distance = pickup.distance_to(dropoff)

        return (
            self.BASE_FARE
            + self.RATE_PER_KM[ride_type] * distance
        )


class SurgePricingStrategy(PricingStrategy):

    def __init__(
        self,
        base_strategy: PricingStrategy,
        multiplier: float
    ):
        if multiplier < 1:
            raise ValueError("Surge multiplier must be >= 1")

        self.base_strategy = base_strategy
        self.multiplier = multiplier

    def calculate_fare(
        self,
        pickup: Location,
        dropoff: Location,
        ride_type: RideType
    ) -> float:

        base_fare = self.base_strategy.calculate_fare(
            pickup, dropoff, ride_type
        )

        return base_fare * self.multiplier


# ============================================================
# 9. RIDE SHARING SERVICE - FACADE
# ============================================================

class RideSharingService:

    def __init__(
        self,
        pricing_strategy: PricingStrategy,
        matching_strategy: DriverMatchingStrategy
    ):
        self.riders: Dict[str, Rider] = {}
        self.drivers: Dict[str, Driver] = {}
        self.trips: Dict[str, Trip] = {}

        self.pricing_strategy = pricing_strategy
        self.matching_strategy = matching_strategy

        # Protects trip acceptance and driver assignment.
        self.lock = threading.RLock()

    def set_pricing_strategy(
        self,
        strategy: PricingStrategy
    ) -> None:
        self.pricing_strategy = strategy

    def set_matching_strategy(
        self,
        strategy: DriverMatchingStrategy
    ) -> None:
        self.matching_strategy = strategy

    # --------------------------------------------------------
    # Registration
    # --------------------------------------------------------

    def register_rider(
        self,
        name: str,
        contact: str,
        payment_method: PaymentMethod
    ) -> Rider:

        rider = Rider(name, contact, payment_method)
        self.riders[rider.id] = rider
        return rider

    def register_driver(
        self,
        name: str,
        contact: str,
        vehicle: Vehicle,
        location: Location
    ) -> Driver:

        driver = Driver(name, contact, vehicle, location)
        self.drivers[driver.id] = driver
        return driver

    # --------------------------------------------------------
    # Request a ride
    # --------------------------------------------------------

    def request_ride(
        self,
        rider_id: str,
        pickup: Location,
        dropoff: Location,
        ride_type: RideType
    ) -> Trip:

        with self.lock:
            rider = self._get_rider(rider_id)

            if any(
                trip.rider == rider and trip.is_active()
                for trip in self.trips.values()
            ):
                raise InvalidTripOperationException(
                    "Rider already has an active trip"
                )

            drivers = self.matching_strategy.find_drivers(
                list(self.drivers.values()),
                pickup,
                ride_type
            )

            if not drivers:
                raise NoDriversAvailableException(
                    "No suitable drivers available"
                )

            fare = self.pricing_strategy.calculate_fare(
                pickup, dropoff, ride_type
            )

            trip = Trip(
                rider,
                pickup,
                dropoff,
                ride_type,
                fare
            )

            trip.offered_driver_ids = {
                driver.id for driver in drivers
            }

            self.trips[trip.id] = trip

            for driver in drivers:
                print(
                    f"Ride offer sent to {driver.name} "
                    f"for trip {trip.id}"
                )

            return trip

    # --------------------------------------------------------
    # Accept or decline a ride
    # --------------------------------------------------------

    def accept_ride(
        self,
        driver_id: str,
        trip_id: str
    ) -> None:

        with self.lock:
            driver = self._get_driver(driver_id)
            trip = self._get_trip(trip_id)

            if trip.status != TripStatus.REQUESTED:
                raise TripNotAvailableException(
                    "Trip is no longer available"
                )

            if driver_id not in trip.offered_driver_ids:
                raise TripNotAvailableException(
                    "No offer was sent to this driver"
                )

            if driver.status != DriverStatus.ONLINE:
                raise TripNotAvailableException(
                    "Driver is not available"
                )

            trip.assign_driver(driver)
            driver.status = DriverStatus.IN_TRIP

            print(f"{driver.name} accepted trip {trip.id}")

    def decline_ride(
        self,
        driver_id: str,
        trip_id: str
    ) -> None:

        with self.lock:
            driver = self._get_driver(driver_id)
            trip = self._get_trip(trip_id)

            if trip.status != TripStatus.REQUESTED:
                raise TripNotAvailableException(
                    "Trip is no longer available"
                )

            if driver_id not in trip.offered_driver_ids:
                raise TripNotAvailableException(
                    "No offer was sent to this driver"
                )

            trip.offered_driver_ids.remove(driver_id)

            print(f"{driver.name} declined trip {trip.id}")

            if not trip.offered_driver_ids:
                trip.cancel()
                print("All drivers declined. Trip cancelled.")

    # --------------------------------------------------------
    # Trip lifecycle
    # --------------------------------------------------------

    def start_trip(self, trip_id: str) -> None:

        with self.lock:
            trip = self._get_trip(trip_id)
            trip.start()

    def end_trip(self, trip_id: str) -> None:

        with self.lock:
            trip = self._get_trip(trip_id)

            trip.complete()

            driver = trip.driver
            rider = trip.rider

            driver.current_location = trip.dropoff_location
            driver.status = DriverStatus.ONLINE

            rider.add_trip_to_history(trip)
            driver.add_trip_to_history(trip)

            self._process_payment(trip)

    def cancel_trip(self, trip_id: str) -> None:

        with self.lock:
            trip = self._get_trip(trip_id)

            trip.cancel()

            if trip.driver is not None:
                trip.driver.status = DriverStatus.ONLINE

            print(f"Trip {trip.id} cancelled")

    # --------------------------------------------------------
    # Payment
    # --------------------------------------------------------

    def _process_payment(self, trip: Trip) -> None:

        success = trip.rider.payment_method.charge(trip.fare)

        status = (
            PaymentStatus.SUCCESS
            if success else PaymentStatus.FAILED
        )

        trip.payment = Payment(
            trip.id,
            trip.fare,
            status
        )

        if success:
            trip.driver.earnings += trip.fare

        print(f"Payment status: {status.value}")

    # --------------------------------------------------------
    # Lookups
    # --------------------------------------------------------

    def _get_rider(self, rider_id: str) -> Rider:
        if rider_id not in self.riders:
            raise KeyError("Rider not found")

        return self.riders[rider_id]

    def _get_driver(self, driver_id: str) -> Driver:
        if driver_id not in self.drivers:
            raise KeyError("Driver not found")

        return self.drivers[driver_id]

    def _get_trip(self, trip_id: str) -> Trip:
        if trip_id not in self.trips:
            raise KeyError("Trip not found")

        return self.trips[trip_id]


# ============================================================
# 10. DEMO
# ============================================================

def main():

    service = RideSharingService(
        VehicleBasedPricingStrategy(),
        NearestDriverMatchingStrategy()
    )

    pickup = Location(12.9716, 77.5946)
    dropoff = Location(13.0100, 77.6400)

    rider = service.register_rider(
        "Alice",
        "1234567890",
        CardPayment("4242")
    )

    driver = service.register_driver(
        "Bob",
        "9876543210",
        Vehicle("KA01-1234", "Toyota Prius", RideType.SEDAN),
        Location(12.9750, 77.5990)
    )

    driver.go_online()

    # Request
    trip = service.request_ride(
        rider.id,
        pickup,
        dropoff,
        RideType.SEDAN
    )

    print("Estimated fare:", trip.fare)

    # Accept
    service.accept_ride(driver.id, trip.id)

    # Start
    service.start_trip(trip.id)

    # Complete and pay
    service.end_trip(trip.id)

    print("Trip status:", trip.status.value)
    print("Payment status:", trip.payment.status.value)
    print("Driver earnings:", driver.earnings)


if __name__ == "__main__":
    main()
