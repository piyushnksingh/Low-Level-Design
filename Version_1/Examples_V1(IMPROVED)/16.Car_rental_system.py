import uuid
from abc import ABC, abstractmethod
from datetime import date
from enum import Enum
from typing import Dict, List, Optional


class CarType(Enum):
    ECONOMY = "ECONOMY"
    SEDAN = "SEDAN"
    SUV = "SUV"
    LUXURY = "LUXURY"

class ReservationStatus(Enum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"

class Car:
    def __init__(self, make: str, model: str, year: int, license_plate: str,
                 rental_price_per_day: float, car_type: CarType):
        self.make = make
        self.model = model
        self.year = year
        self.license_plate = license_plate
        self.rental_price_per_day = rental_price_per_day
        self.car_type = car_type

class Customer:
    def __init__(self, name: str, contact_info: str, drivers_license_number: str):
        self.name = name
        self.contact_info = contact_info
        self.drivers_license_number = drivers_license_number

class Reservation:

    def __init__(
        self,
        customer: Customer,
        car: Car,
        start_date: date,
        end_date: date
    ):
        self.reservation_id = "RES" + str(uuid.uuid4())[:8].upper()
        self.customer = customer
        self.car = car
        self.start_date = start_date
        self.end_date = end_date
        self.status = ReservationStatus.CONFIRMED
        self.total_price = self._calculate_total_price()

    def _calculate_total_price(self) -> float:
        days = (self.end_date - self.start_date).days + 1
        return self.car.rental_price_per_day * days

    def update_dates(self, start_date: date, end_date: date):
        self.start_date = start_date
        self.end_date = end_date
        self.total_price = self._calculate_total_price()

    def cancel(self):
        self.status = ReservationStatus.CANCELLED

class PaymentProcessor(ABC):
    @abstractmethod
    def process_payment(self, amount: float) -> bool:
        pass

class CreditCardPaymentProcessor(PaymentProcessor):
    def process_payment(self, amount: float) -> bool:
        print(f"Processing credit card payment of ${amount:.2f}")
        return True

class PayPalPaymentProcessor(PaymentProcessor):
    def process_payment(self, amount: float) -> bool:
        print(f"Processing PayPal payment of ${amount:.2f}")
        return True


class RentalSystem:

    def __init__(self, payment_processor: PaymentProcessor):
        self._cars: Dict[str, Car] = {}
        self._reservations: Dict[str, Reservation] = {}
        self._payment_processor = payment_processor

    # ---------------- Car management ----------------

    def add_car(self, car: Car):
        self._cars[car.license_plate] = car

    def remove_car(self, license_plate: str):
        self._cars.pop(license_plate, None)

    # ---------------- Availability ----------------

    def _overlaps(
        self,
        existing: Reservation,
        start_date: date,
        end_date: date
    ) -> bool:
        return (
            start_date <= existing.end_date
            and end_date >= existing.start_date
        )

    def _is_car_available(
        self,
        car: Car,
        start_date: date,
        end_date: date,
        exclude_reservation_id: Optional[str] = None
    ) -> bool:

        for reservation in self._reservations.values():

            if reservation.reservation_id == exclude_reservation_id:
                continue

            if (
                reservation.car.license_plate == car.license_plate
                and reservation.status == ReservationStatus.CONFIRMED
                and self._overlaps(reservation, start_date, end_date)
            ):
                return False

        return True

    # ---------------- Search cars ----------------

    def search_cars(
        self,
        start_date: date,
        end_date: date,
        car_type: Optional[CarType] = None,
        max_price_per_day: Optional[float] = None
    ) -> List[Car]:

        self._validate_dates(start_date, end_date)

        results = []

        for car in self._cars.values():

            if car_type is not None and car.car_type != car_type:
                continue

            if (
                max_price_per_day is not None
                and car.rental_price_per_day > max_price_per_day
            ):
                continue

            if self._is_car_available(car, start_date, end_date):
                results.append(car)

        return results

    # ---------------- Reservation management ----------------

    def make_reservation(
        self,
        customer: Customer,
        car: Car,
        start_date: date,
        end_date: date
    ) -> Optional[Reservation]:

        self._validate_dates(start_date, end_date)

        if self._cars.get(car.license_plate) is not car:
            raise ValueError("Car is not registered in the system.")

        if not self._is_car_available(car, start_date, end_date):
            print("Car is unavailable for the selected dates.")
            return None

        reservation = Reservation(
            customer, car, start_date, end_date
        )

        self._reservations[reservation.reservation_id] = reservation

        return reservation

    def modify_reservation(
        self,
        reservation_id: str,
        new_start_date: date,
        new_end_date: date
    ) -> Optional[Reservation]:

        self._validate_dates(new_start_date, new_end_date)

        reservation = self._reservations.get(reservation_id)

        if (
            reservation is None
            or reservation.status != ReservationStatus.CONFIRMED
        ):
            return None

        if not self._is_car_available(
            reservation.car,
            new_start_date,
            new_end_date,
            exclude_reservation_id=reservation_id
        ):
            print("Car is unavailable for the new dates.")
            return None

        reservation.update_dates(new_start_date, new_end_date)

        return reservation

    def cancel_reservation(self, reservation_id: str) -> bool:

        reservation = self._reservations.get(reservation_id)

        if (
            reservation is None
            or reservation.status != ReservationStatus.CONFIRMED
        ):
            return False

        reservation.cancel()
        return True

    # ---------------- Payment ----------------

    def process_payment(self, reservation_id: str) -> bool:

        reservation = self._reservations.get(reservation_id)

        if (
            reservation is None
            or reservation.status != ReservationStatus.CONFIRMED
        ):
            return False

        return self._payment_processor.process_payment(
            reservation.total_price
        )

    # ---------------- Validation ----------------

    @staticmethod
    def _validate_dates(start_date: date, end_date: date):
        if start_date > end_date:
            raise ValueError("Start date cannot be after end date.")


# ---------------------------------------------------------
# 8. Demo
# ---------------------------------------------------------

def main():

    from datetime import timedelta

    system = RentalSystem(CreditCardPaymentProcessor())

    system.add_car(
        Car("Toyota", "Camry", 2022, "ABC123", 50, CarType.SEDAN)
    )

    system.add_car(
        Car("Honda", "CRV", 2021, "XYZ789", 65, CarType.SUV)
    )

    alice = Customer("Alice", "alice@email.com", "DL1234")
    bob = Customer("Bob", "bob@email.com", "DL5678")

    today = date.today()

    # 1. Search available cars
    available = system.search_cars(
        today,
        today + timedelta(days=2),
        car_type=CarType.SEDAN,
        max_price_per_day=60
    )

    print("Available cars:", [car.model for car in available])

    # 2. Make reservation
    camry = available[0]

    reservation = system.make_reservation(
        alice,
        camry,
        today,
        today + timedelta(days=2)
    )

    print("Reservation:", reservation.reservation_id)
    print("Total price:", reservation.total_price)

    # 3. Process payment
    system.process_payment(reservation.reservation_id)

    # 4. Attempt overlapping reservation
    overlapping = system.make_reservation(
        bob,
        camry,
        today + timedelta(days=1),
        today + timedelta(days=3)
    )

    print("Overlapping booking:", overlapping)

    # 5. Modify reservation
    modified = system.modify_reservation(
        reservation.reservation_id,
        today + timedelta(days=5),
        today + timedelta(days=6)
    )

    print("Modified:", modified is not None)

    # 6. Cancel reservation
    cancelled = system.cancel_reservation(
        reservation.reservation_id
    )

    print("Cancelled:", cancelled)


if __name__ == "__main__":
    main()
