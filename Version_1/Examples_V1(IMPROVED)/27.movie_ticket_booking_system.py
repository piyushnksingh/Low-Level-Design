
from enum import Enum
from datetime import datetime, timedelta
from decimal import Decimal
from threading import RLock
from uuid import uuid4


# ============================================================
# 1. ENUMS
# ============================================================

class SeatType(Enum):
    REGULAR = "REGULAR"
    PREMIUM = "PREMIUM"
    RECLINER = "RECLINER"


class SeatStatus(Enum):
    AVAILABLE = "AVAILABLE"
    LOCKED = "LOCKED"
    BOOKED = "BOOKED"


class BookingStatus(Enum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class PaymentStatus(Enum):
    SUCCESS = "SUCCESS"
    REFUNDED = "REFUNDED"


# ============================================================
# 2. DOMAIN ENTITIES
# ============================================================

class User:
    def __init__(self, name: str, email: str):
        self.id = str(uuid4())
        self.name = name
        self.email = email


class Movie:
    def __init__(self, title: str, duration: int, language: str):
        self.id = str(uuid4())
        self.title = title
        self.duration = duration
        self.language = language


class Seat:
    """
    Represents a physical seat in a screen.
    Its properties do not change between shows.
    """

    def __init__(self, seat_id: str, seat_type: SeatType):
        self.id = seat_id
        self.seat_type = seat_type


class Screen:
    def __init__(self, screen_id: str):
        self.id = screen_id
        self.seats = {}

    def add_seat(self, seat: Seat):
        self.seats[seat.id] = seat


class Cinema:
    def __init__(self, name: str, city: str):
        self.id = str(uuid4())
        self.name = name
        self.city = city
        self.screens = {}

    def add_screen(self, screen: Screen):
        self.screens[screen.id] = screen


class ShowSeat:
    """
    Represents the availability of a physical seat
    for a particular show.
    """

    def __init__(self, seat: Seat):
        self.seat = seat
        self.status = SeatStatus.AVAILABLE

        self.locked_by = None
        self.lock_expires_at = None
        self.booked_by = None

    def release_if_expired(self):
        if (
            self.status == SeatStatus.LOCKED
            and self.lock_expires_at <= datetime.now()
        ):
            self.status = SeatStatus.AVAILABLE
            self.locked_by = None
            self.lock_expires_at = None

    def get_price(self):
        prices = {
            SeatType.REGULAR: Decimal("200"),
            SeatType.PREMIUM: Decimal("300"),
            SeatType.RECLINER: Decimal("450"),
        }
        return prices[self.seat.seat_type]


class Show:
    def __init__(
        self,
        movie: Movie,
        cinema: Cinema,
        screen: Screen,
        start_time: datetime,
    ):
        if screen.id not in cinema.screens:
            raise ValueError("Screen does not belong to this cinema")

        self.id = str(uuid4())
        self.movie = movie
        self.cinema = cinema
        self.screen = screen
        self.start_time = start_time

        # Each show gets its own seat availability.
        self.show_seats = {
            seat_id: ShowSeat(seat)
            for seat_id, seat in screen.seats.items()
        }


class Payment:
    def __init__(self, amount: Decimal):
        self.id = str(uuid4())
        self.amount = amount
        self.status = PaymentStatus.SUCCESS


class Booking:
    def __init__(
        self,
        user: User,
        show: Show,
        seats: list[ShowSeat],
        payment: Payment,
    ):
        self.id = str(uuid4())
        self.user = user
        self.show = show
        self.seats = list(seats)
        self.payment = payment
        self.status = BookingStatus.CONFIRMED
        self.created_at = datetime.now()

    @property
    def total_amount(self):
        return self.payment.amount


# ============================================================
# 3. SERVICES
# ============================================================

class SeatLockManager:
    """
    Responsible for locking, confirming and releasing seats.

    Uses a lock per show so concurrent booking attempts
    cannot reserve the same seat simultaneously.
    """

    def __init__(self, lock_duration_seconds: int = 300):
        self.lock_duration = timedelta(seconds=lock_duration_seconds)
        self.show_locks = {}
        self.manager_lock = RLock()

    def _get_lock(self, show: Show):
        with self.manager_lock:
            if show.id not in self.show_locks:
                self.show_locks[show.id] = RLock()
            return self.show_locks[show.id]

    def lock_seats(self, show: Show, seat_ids: list[str], user_id: str):
        if not seat_ids:
            raise ValueError("Select at least one seat")

        if len(seat_ids) != len(set(seat_ids)):
            raise ValueError("Duplicate seat IDs are not allowed")

        with self._get_lock(show):
            selected_seats = []

            # Validate every seat before locking any seat.
            for seat_id in seat_ids:
                show_seat = show.show_seats.get(seat_id)

                if show_seat is None:
                    raise ValueError(f"Invalid seat: {seat_id}")

                show_seat.release_if_expired()

                if show_seat.status != SeatStatus.AVAILABLE:
                    raise ValueError(f"Seat {seat_id} is unavailable")

                selected_seats.append(show_seat)

            # Lock all selected seats together.
            expiry = datetime.now() + self.lock_duration

            for show_seat in selected_seats:
                show_seat.status = SeatStatus.LOCKED
                show_seat.locked_by = user_id
                show_seat.lock_expires_at = expiry

            return selected_seats

    def confirm_seats(
        self,
        show: Show,
        seats: list[ShowSeat],
        user_id: str,
        booking_id: str,
    ):
        with self._get_lock(show):
            # Validate all locks before confirming any.
            for seat in seats:
                seat.release_if_expired()

                if (
                    seat.status != SeatStatus.LOCKED
                    or seat.locked_by != user_id
                ):
                    raise ValueError("Seat lock expired or ownership changed")

            for seat in seats:
                seat.status = SeatStatus.BOOKED
                seat.locked_by = None
                seat.lock_expires_at = None
                seat.booked_by = booking_id

    def release_locked_seats(
        self,
        show: Show,
        seats: list[ShowSeat],
        user_id: str,
    ):
        with self._get_lock(show):
            for seat in seats:
                if (
                    seat.status == SeatStatus.LOCKED
                    and seat.locked_by == user_id
                ):
                    seat.status = SeatStatus.AVAILABLE
                    seat.locked_by = None
                    seat.lock_expires_at = None

    def release_booked_seats(
        self,
        show: Show,
        seats: list[ShowSeat],
        booking_id: str,
    ):
        with self._get_lock(show):
            for seat in seats:
                if (
                    seat.status == SeatStatus.BOOKED
                    and seat.booked_by == booking_id
                ):
                    seat.status = SeatStatus.AVAILABLE
                    seat.booked_by = None


class PaymentService:
    """
    Simulates payment processing.
    A real implementation would integrate with a payment gateway.
    """

    def make_payment(self, amount: Decimal) -> Payment:
        if amount <= 0:
            raise ValueError("Invalid payment amount")

        # Simulate successful payment.
        return Payment(amount)

    def refund(self, payment: Payment):
        if payment.status == PaymentStatus.REFUNDED:
            return

        if payment.status != PaymentStatus.SUCCESS:
            raise ValueError("Payment cannot be refunded")

        # Simulate successful refund.
        payment.status = PaymentStatus.REFUNDED


class BookingManager:
    """
    Coordinates the complete booking and cancellation flow.
    """

    def __init__(
        self,
        seat_lock_manager: SeatLockManager,
        payment_service: PaymentService,
    ):
        self.seat_lock_manager = seat_lock_manager
        self.payment_service = payment_service
        self.bookings = {}
        self.lock = RLock()

    def book_tickets(
        self,
        user: User,
        show: Show,
        seat_ids: list[str],
    ) -> Booking:

        # Step 1: Lock selected seats.
        seats = self.seat_lock_manager.lock_seats(
            show, seat_ids, user.id
        )

        payment = None

        try:
            # Step 2: Calculate total price.
            total = sum(
                (seat.get_price() for seat in seats),
                Decimal("0"),
            )

            # Step 3: Process payment.
            payment = self.payment_service.make_payment(total)

            # Step 4: Create booking to get its ID.
            booking = Booking(user, show, seats, payment)

            # Step 5: Confirm seats against this booking.
            self.seat_lock_manager.confirm_seats(
                show, seats, user.id, booking.id
            )

            # Step 6: Save booking.
            with self.lock:
                self.bookings[booking.id] = booking

            return booking

        except Exception:
            # Release any locks still owned by this user.
            self.seat_lock_manager.release_locked_seats(
                show, seats, user.id
            )

            # If payment succeeded but booking failed, compensate.
            if payment is not None:
                self.payment_service.refund(payment)

            raise

    def cancel_booking(self, booking_id: str, user: User):
        with self.lock:
            booking = self.bookings.get(booking_id)

            if booking is None:
                raise ValueError("Booking not found")

            if booking.user.id != user.id:
                raise ValueError("Booking does not belong to this user")

            if booking.status == BookingStatus.CANCELLED:
                raise ValueError("Booking is already cancelled")

            if booking.show.start_time <= datetime.now():
                raise ValueError("Show has already started")

            # Refund before releasing the booked seats.
            self.payment_service.refund(booking.payment)

            self.seat_lock_manager.release_booked_seats(
                booking.show,
                booking.seats,
                booking.id,
            )

            booking.status = BookingStatus.CANCELLED

    def get_booking(self, booking_id: str):
        return self.bookings.get(booking_id)


# ============================================================
# 4. DEMO
# ============================================================

if __name__ == "__main__":

    # Setup
    movie = Movie("Interstellar", 169, "English")

    cinema = Cinema("PVR Cinemas", "Hyderabad")

    screen = Screen("SCREEN-1")
    screen.add_seat(Seat("A1", SeatType.REGULAR))
    screen.add_seat(Seat("A2", SeatType.REGULAR))
    screen.add_seat(Seat("B1", SeatType.PREMIUM))
    screen.add_seat(Seat("C1", SeatType.RECLINER))

    cinema.add_screen(screen)

    show = Show(
        movie,
        cinema,
        screen,
        datetime.now() + timedelta(hours=2),
    )

    user = User("Alice", "alice@example.com")

    seat_lock_manager = SeatLockManager()
    payment_service = PaymentService()

    booking_manager = BookingManager(
        seat_lock_manager,
        payment_service,
    )

    # Book tickets
    booking = booking_manager.book_tickets(
        user,
        show,
        ["A1", "A2"],
    )

    print("Booking ID:", booking.id)
    print("Amount:", booking.total_amount)
    print("Status:", booking.status.value)

    # Cancel booking
    booking_manager.cancel_booking(booking.id, user)

    print("After cancellation:", booking.status.value)
