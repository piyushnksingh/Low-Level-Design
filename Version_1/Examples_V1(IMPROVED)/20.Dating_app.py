
from abc import ABC, abstractmethod
from enum import Enum
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
from typing import List, Dict, Optional


# ============================================================
# 1. ENUMS
# ============================================================

class Gender(Enum):
    MALE = "Male"
    FEMALE = "Female"
    NON_BINARY = "Non-binary"
    OTHER = "Other"


class SwipeAction(Enum):
    LEFT = "LEFT"      # Dislike
    RIGHT = "RIGHT"    # Like


class MatcherType(Enum):
    BASIC = "BASIC"
    INTERESTS_BASED = "INTERESTS_BASED"
    LOCATION_BASED = "LOCATION_BASED"


# ============================================================
# 2. OBSERVER PATTERN - NOTIFICATION SYSTEM
# ============================================================

class NotificationObserver(ABC):

    @abstractmethod
    def update(self, message: str):
        pass


class UserNotificationObserver(NotificationObserver):

    def __init__(self, user_id: str):
        self.user_id = user_id

    def update(self, message: str):
        print(f"Notification for user {self.user_id}: {message}")


class NotificationService:
    # Singleton
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.observers = {}

        return cls._instance

    @classmethod
    def get_instance(cls):
        return cls()

    def register_observer(self, user_id: str,
                          observer: NotificationObserver):
        self.observers[user_id] = observer

    def remove_observer(self, user_id: str):
        self.observers.pop(user_id, None)

    def notify_user(self, user_id: str, message: str):
        observer = self.observers.get(user_id)

        if observer:
            observer.update(message)

    def notify_all(self, message: str):
        for observer in self.observers.values():
            observer.update(message)


# ============================================================
# 3. BASIC MODELS
# ============================================================

class Location:

    def __init__(self, latitude: float = 0.0,
                 longitude: float = 0.0):

        self.latitude = latitude
        self.longitude = longitude

    def get_latitude(self):
        return self.latitude

    def get_longitude(self):
        return self.longitude

    def set_latitude(self, latitude: float):
        self.latitude = latitude

    def set_longitude(self, longitude: float):
        self.longitude = longitude

    # Haversine formula calculates distance between coordinates.
    def distance_in_km(self, other: "Location") -> float:

        earth_radius_km = 6371.0

        d_lat = radians(other.latitude - self.latitude)
        d_lon = radians(other.longitude - self.longitude)

        a = (
            sin(d_lat / 2) ** 2
            + cos(radians(self.latitude))
            * cos(radians(other.latitude))
            * sin(d_lon / 2) ** 2
        )

        c = 2 * atan2(sqrt(a), sqrt(1 - a))

        return earth_radius_km * c


class Interest:

    def __init__(self, name: str, category: str):
        self.name = name
        self.category = category

    def get_name(self):
        return self.name

    def get_category(self):
        return self.category


class Preference:

    def __init__(self):

        self.interested_in = []
        self.min_age = 18
        self.max_age = 100
        self.max_distance = 100.0
        self.interests = []

    def add_gender_preference(self, gender: Gender):
        if gender not in self.interested_in:
            self.interested_in.append(gender)

    def remove_gender_preference(self, gender: Gender):
        if gender in self.interested_in:
            self.interested_in.remove(gender)

    def set_age_range(self, min_age: int, max_age: int):
        self.min_age = min_age
        self.max_age = max_age

    def set_max_distance(self, distance: float):
        self.max_distance = distance

    def add_interest(self, interest: str):
        if interest not in self.interests:
            self.interests.append(interest)

    def remove_interest(self, interest: str):
        if interest in self.interests:
            self.interests.remove(interest)

    def is_interested_in_gender(self, gender: Gender) -> bool:
        return gender in self.interested_in

    def is_age_in_range(self, age: int) -> bool:
        return self.min_age <= age <= self.max_age

    def is_distance_acceptable(self, distance: float) -> bool:
        return distance <= self.max_distance

    def get_interests(self):
        return self.interests

    def get_interested_genders(self):
        return self.interested_in

    def get_min_age(self):
        return self.min_age

    def get_max_age(self):
        return self.max_age

    def get_max_distance(self):
        return self.max_distance


# ============================================================
# 4. MESSAGE SYSTEM
# ============================================================

class Message:

    def __init__(self, sender_id: str, content: str):

        self.sender_id = sender_id
        self.content = content
        self.timestamp = datetime.now()

    def get_sender_id(self):
        return self.sender_id

    def get_content(self):
        return self.content

    def get_timestamp(self):
        return self.timestamp

    def get_formatted_time(self):
        return self.timestamp.strftime("%Y-%m-%d %H:%M:%S")


class ChatRoom:

    def __init__(self, room_id: str,
                 user1_id: str, user2_id: str):

        self.id = room_id
        self.participant_ids = [user1_id, user2_id]
        self.messages: List[Message] = []

    def get_id(self):
        return self.id

    def add_message(self, sender_id: str, content: str):

        if not self.has_participant(sender_id):
            raise ValueError("Sender is not a participant.")

        self.messages.append(Message(sender_id, content))

    def has_participant(self, user_id: str) -> bool:
        return user_id in self.participant_ids

    def get_messages(self):
        return self.messages

    def get_participants(self):
        return self.participant_ids

    def display_chat(self):

        print(f"===== Chat Room: {self.id} =====")

        for message in self.messages:

            print(
                f"[{message.get_formatted_time()}] "
                f"{message.get_sender_id()}: "
                f"{message.get_content()}"
            )

        print("=========================")


# ============================================================
# 5. PROFILE SYSTEM
# ============================================================

class UserProfile:

    def __init__(self):

        self.name = ""
        self.age = 0
        self.gender = Gender.OTHER
        self.bio = ""
        self.photos = []
        self.interests: List[Interest] = []
        self.location = Location()

    def set_name(self, name: str):
        self.name = name

    def set_age(self, age: int):
        self.age = age

    def set_gender(self, gender: Gender):
        self.gender = gender

    def set_bio(self, bio: str):
        self.bio = bio

    def add_photo(self, photo_url: str):
        self.photos.append(photo_url)

    def remove_photo(self, photo_url: str):
        if photo_url in self.photos:
            self.photos.remove(photo_url)

    def add_interest(self, name: str, category: str):
        self.interests.append(Interest(name, category))

    def remove_interest(self, name: str):

        self.interests = [
            interest
            for interest in self.interests
            if interest.get_name() != name
        ]

    def set_location(self, location: Location):
        self.location = location

    def get_name(self):
        return self.name

    def get_age(self):
        return self.age

    def get_gender(self):
        return self.gender

    def get_bio(self):
        return self.bio

    def get_photos(self):
        return self.photos

    def get_interests(self):
        return self.interests

    def get_location(self):
        return self.location

    def display(self):

        print("===== Profile =====")
        print(f"Name: {self.name}")
        print(f"Age: {self.age}")
        print(f"Gender: {self.gender.value}")
        print(f"Bio: {self.bio}")

        print(f"Photos: {', '.join(self.photos)}")

        print("Interests:")

        for interest in self.interests:
            print(
                f"- {interest.get_name()} "
                f"({interest.get_category()})"
            )

        print(
            f"Location: {self.location.get_latitude()}, "
            f"{self.location.get_longitude()}"
        )

        print("===================")


# ============================================================
# 6. USER SYSTEM
# ============================================================

class User:

    def __init__(self, user_id: str):

        self.id = user_id

        self.profile = UserProfile()
        self.preference = Preference()

        # user_id -> SwipeAction
        self.swipe_history: Dict[str, SwipeAction] = {}

        self.notification_observer = UserNotificationObserver(user_id)

        NotificationService.get_instance().register_observer(
            user_id,
            self.notification_observer
        )

    def get_id(self):
        return self.id

    def get_profile(self):
        return self.profile

    def get_preference(self):
        return self.preference

    def swipe(self, other_user_id: str, action: SwipeAction):
        self.swipe_history[other_user_id] = action

    def has_liked(self, other_user_id: str) -> bool:

        return (
            self.swipe_history.get(other_user_id)
            == SwipeAction.RIGHT
        )

    def has_disliked(self, other_user_id: str) -> bool:

        return (
            self.swipe_history.get(other_user_id)
            == SwipeAction.LEFT
        )

    def has_interacted_with(self, other_user_id: str) -> bool:
        return other_user_id in self.swipe_history

    def display_profile(self):
        self.profile.display()

    def cleanup(self):
        NotificationService.get_instance().remove_observer(self.id)


# ============================================================
# 7. STRATEGY PATTERN - LOCATION SERVICE
# ============================================================

class LocationStrategy(ABC):

    @abstractmethod
    def find_nearby_users(
        self,
        location: Location,
        max_distance: float,
        all_users: List[User]
    ) -> List[User]:
        pass


class BasicLocationStrategy(LocationStrategy):

    def find_nearby_users(
        self,
        location: Location,
        max_distance: float,
        all_users: List[User]
    ) -> List[User]:

        nearby_users = []

        for user in all_users:

            distance = location.distance_in_km(
                user.get_profile().get_location()
            )

            if distance <= max_distance:
                nearby_users.append(user)

        return nearby_users


class LocationService:

    # Singleton
    _instance = None

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance.strategy = BasicLocationStrategy()

        return cls._instance

    @classmethod
    def get_instance(cls):
        return cls()

    def set_strategy(self, strategy: LocationStrategy):
        self.strategy = strategy

    def find_nearby_users(
        self,
        location: Location,
        max_distance: float,
        all_users: List[User]
    ) -> List[User]:

        return self.strategy.find_nearby_users(
            location,
            max_distance,
            all_users
        )


# ============================================================
# 8. STRATEGY PATTERN - MATCHING SYSTEM
# ============================================================

class Matcher(ABC):

    @abstractmethod
    def calculate_match_score(
        self,
        user1: User,
        user2: User
    ) -> float:
        pass


class BasicMatcher(Matcher):

    def calculate_match_score(
        self,
        user1: User,
        user2: User
    ) -> float:

        pref1 = user1.get_preference()
        pref2 = user2.get_preference()

        profile1 = user1.get_profile()
        profile2 = user2.get_profile()

        # Both users must satisfy each other's gender preference.
        if not (
            pref1.is_interested_in_gender(profile2.get_gender())
            and pref2.is_interested_in_gender(profile1.get_gender())
        ):
            return 0.0

        # Both users must satisfy each other's age preference.
        if not (
            pref1.is_age_in_range(profile2.get_age())
            and pref2.is_age_in_range(profile1.get_age())
        ):
            return 0.0

        distance = profile1.get_location().distance_in_km(
            profile2.get_location()
        )

        # Both users must satisfy each other's distance preference.
        if not (
            pref1.is_distance_acceptable(distance)
            and pref2.is_distance_acceptable(distance)
        ):
            return 0.0

        return 0.5


class InterestsBasedMatcher(Matcher):

    def calculate_match_score(
        self,
        user1: User,
        user2: User
    ) -> float:

        # First verify basic compatibility.
        base_score = BasicMatcher().calculate_match_score(
            user1, user2
        )

        if base_score == 0.0:
            return 0.0

        interests1 = {
            interest.get_name()
            for interest in user1.get_profile().get_interests()
        }

        interests2 = {
            interest.get_name()
            for interest in user2.get_profile().get_interests()
        }

        shared_interests = len(interests1.intersection(interests2))

        max_interests = max(len(interests1), len(interests2))

        interest_score = (
            0.5 * shared_interests / max_interests
            if max_interests > 0
            else 0.0
        )

        return base_score + interest_score


class LocationBasedMatcher(Matcher):

    def calculate_match_score(
        self,
        user1: User,
        user2: User
    ) -> float:

        # First verify basic and interest compatibility.
        base_score = InterestsBasedMatcher().calculate_match_score(
            user1, user2
        )

        if base_score == 0.0:
            return 0.0

        distance = (
            user1.get_profile()
            .get_location()
            .distance_in_km(
                user2.get_profile().get_location()
            )
        )

        max_distance = min(
            user1.get_preference().get_max_distance(),
            user2.get_preference().get_max_distance()
        )

        proximity_score = (
            0.2 * (1.0 - distance / max_distance)
            if max_distance > 0
            else 0.0
        )

        return base_score + proximity_score


# ============================================================
# 9. FACTORY PATTERN - MATCHER FACTORY
# ============================================================

class MatcherFactory:

    @staticmethod
    def create_matcher(matcher_type: MatcherType) -> Matcher:

        if matcher_type == MatcherType.BASIC:
            return BasicMatcher()

        elif matcher_type == MatcherType.INTERESTS_BASED:
            return InterestsBasedMatcher()

        elif matcher_type == MatcherType.LOCATION_BASED:
            return LocationBasedMatcher()

        return BasicMatcher()


# ============================================================
# 10. FACADE + SINGLETON - DATING APP
# ============================================================

class DatingApp:

    # Singleton
    _instance = None

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance.users = []
            cls._instance.chat_rooms = []

            # Default matching strategy.
            cls._instance.matcher = MatcherFactory.create_matcher(
                MatcherType.LOCATION_BASED
            )

        return cls._instance

    @classmethod
    def get_instance(cls):
        return cls()

    def set_matcher(self, matcher_type: MatcherType):

        self.matcher = MatcherFactory.create_matcher(
            matcher_type
        )

    def create_user(self, user_id: str) -> User:

        if self.get_user_by_id(user_id):
            raise ValueError("User already exists.")

        user = User(user_id)

        self.users.append(user)

        return user

    def get_user_by_id(self, user_id: str) -> Optional[User]:

        for user in self.users:

            if user.get_id() == user_id:
                return user

        return None

    def find_nearby_users(
        self,
        user_id: str,
        max_distance: float = 5.0
    ) -> List[User]:

        user = self.get_user_by_id(user_id)

        if user is None:
            return []

        nearby_users = LocationService.get_instance().find_nearby_users(
            user.get_profile().get_location(),
            max_distance,
            self.users
        )

        filtered_users = []

        for other_user in nearby_users:

            # Exclude the current user.
            if other_user.get_id() == user_id:
                continue

            # Exclude users already swiped.
            if user.has_interacted_with(other_user.get_id()):
                continue

            # Check mutual preference compatibility.
            score = self.matcher.calculate_match_score(
                user, other_user
            )

            if score > 0:
                filtered_users.append(other_user)

        return filtered_users

    def swipe(
        self,
        user_id: str,
        target_user_id: str,
        action: SwipeAction
    ) -> bool:

        user = self.get_user_by_id(user_id)

        target_user = self.get_user_by_id(target_user_id)

        if user is None or target_user is None:
            print("User not found.")
            return False

        if user_id == target_user_id:
            print("Cannot swipe on yourself.")
            return False

        user.swipe(target_user_id, action)

        # A match occurs when both users swipe right.
        if (
            action == SwipeAction.RIGHT
            and target_user.has_liked(user_id)
        ):

            # Prevent duplicate chat rooms.
            if self.get_chat_room(user_id, target_user_id):
                return True

            chat_room_id = f"{min(user_id, target_user_id)}_{max(user_id, target_user_id)}"

            chat_room = ChatRoom(
                chat_room_id,
                user_id,
                target_user_id
            )

            self.chat_rooms.append(chat_room)

            # Notify both users.
            notification_service = NotificationService.get_instance()

            notification_service.notify_user(
                user_id,
                f"You have a new match with "
                f"{target_user.get_profile().get_name()}!"
            )

            notification_service.notify_user(
                target_user_id,
                f"You have a new match with "
                f"{user.get_profile().get_name()}!"
            )

            return True

        return False

    def get_chat_room(
        self,
        user1_id: str,
        user2_id: str
    ) -> Optional[ChatRoom]:

        for chat_room in self.chat_rooms:

            if (
                chat_room.has_participant(user1_id)
                and chat_room.has_participant(user2_id)
            ):
                return chat_room

        return None

    def send_message(
        self,
        sender_id: str,
        receiver_id: str,
        content: str
    ):

        chat_room = self.get_chat_room(
            sender_id,
            receiver_id
        )

        if chat_room is None:
            print("No chat room found between these users.")
            return

        sender = self.get_user_by_id(sender_id)

        if sender is None:
            print("Sender not found.")
            return

        chat_room.add_message(sender_id, content)

        # Notify the receiver.
        NotificationService.get_instance().notify_user(
            receiver_id,
            f"New message from {sender.get_profile().get_name()}"
        )

    def display_user(self, user_id: str):

        user = self.get_user_by_id(user_id)

        if user is None:
            print("User not found.")
            return

        user.display_profile()

    def display_chat_room(
        self,
        user1_id: str,
        user2_id: str
    ):

        chat_room = self.get_chat_room(
            user1_id,
            user2_id
        )

        if chat_room is None:
            print("No chat room found between these users.")
            return

        chat_room.display_chat()


# ============================================================
# 11. MAIN - DEMONSTRATION
# ============================================================

if __name__ == "__main__":

    # Get DatingApp singleton instance.
    app = DatingApp.get_instance()

    # --------------------------------------------------------
    # Create users
    # --------------------------------------------------------

    user1 = app.create_user("user1")
    user2 = app.create_user("user2")

    # --------------------------------------------------------
    # User 1 profile
    # --------------------------------------------------------

    profile1 = user1.get_profile()

    profile1.set_name("Rohan")
    profile1.set_age(28)
    profile1.set_gender(Gender.MALE)
    profile1.set_bio("I am a software developer")

    profile1.add_photo("rohan_photo1.jpg")

    profile1.add_interest("Coding", "Programming")
    profile1.add_interest("Travel", "Lifestyle")
    profile1.add_interest("Music", "Entertainment")

    # User 1 preferences.
    pref1 = user1.get_preference()

    pref1.add_gender_preference(Gender.FEMALE)
    pref1.set_age_range(25, 30)
    pref1.set_max_distance(10.0)

    pref1.add_interest("Coding")
    pref1.add_interest("Travel")

    # --------------------------------------------------------
    # User 2 profile
    # --------------------------------------------------------

    profile2 = user2.get_profile()

    profile2.set_name("Neha")
    profile2.set_age(27)
    profile2.set_gender(Gender.FEMALE)

    profile2.set_bio(
        "Art teacher who loves painting and traveling."
    )

    profile2.add_photo("neha_photo1.jpg")

    profile2.add_interest("Painting", "Art")
    profile2.add_interest("Travel", "Lifestyle")
    profile2.add_interest("Music", "Entertainment")

    # User 2 preferences.
    pref2 = user2.get_preference()

    pref2.add_gender_preference(Gender.MALE)
    pref2.set_age_range(27, 30)
    pref2.set_max_distance(15.0)

    pref2.add_interest("Coding")
    pref2.add_interest("Movies")

    # --------------------------------------------------------
    # Set locations
    # --------------------------------------------------------

    location1 = Location(1.01, 1.02)
    profile1.set_location(location1)

    location2 = Location(1.03, 1.04)
    profile2.set_location(location2)

    # --------------------------------------------------------
    # Display profiles
    # --------------------------------------------------------

    print("---- User Profiles ----")

    app.display_user("user1")
    app.display_user("user2")

    # --------------------------------------------------------
    # Find nearby users
    # --------------------------------------------------------

    print("\n---- Nearby Users for user1 (within 5km) ----")

    nearby_users = app.find_nearby_users("user1", 5.0)

    print(f"Found {len(nearby_users)} nearby users")

    for user in nearby_users:

        print(
            f"- {user.get_profile().get_name()} "
            f"({user.get_id()})"
        )

    # --------------------------------------------------------
    # Swipe actions
    # --------------------------------------------------------

    print("\n---- Swipe Actions ----")

    print("User1 swipes right on User2")

    app.swipe(
        "user1",
        "user2",
        SwipeAction.RIGHT
    )

    print("User2 swipes right on User1")

    app.swipe(
        "user2",
        "user1",
        SwipeAction.RIGHT
    )

    # --------------------------------------------------------
    # Chat
    # --------------------------------------------------------

    print("\n---- Chat Room ----")

    app.send_message(
        "user1",
        "user2",
        "Hi Neha, Kaise ho?"
    )

    app.send_message(
        "user2",
        "user1",
        "Hi Rohan, Ma bdiya tum btao"
    )

    app.display_chat_room("user1", "user2")
