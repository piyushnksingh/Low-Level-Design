import threading
import time
from abc import abstractmethod, ABC
from typing import Set, Dict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

class Message:
    def __init__(self, payload: str):
        self._payload = payload
        self._timestamp = datetime.now()

    def get_payload(self) -> str:
        return self._payload

    def get_timestamp(self) -> datetime:
        return self._timestamp

    def __str__(self):
        return f"Message{{payload='{self._payload}'}}"

class Subscriber(ABC):
    def __init__(self, subscriber_id: str):
        self._id = subscriber_id

    @abstractmethod
    def get_id(self) -> str:
        pass

    @abstractmethod
    def on_message(self, message: Message):
        pass

class AlertSubscriber(Subscriber):
    def get_id(self) -> str:
        return self._id

    def on_message(self, message: Message):
        print(f"!!! [ALERT - {self._id}] {message.get_payload()} !!!")

class NewsSubscriber(Subscriber):
    def get_id(self) -> str:
        return self._id

    def on_message(self, message: Message):
        print(f"[Subscriber {self._id}] received message '{message.get_payload()}'")

class Topic:
    def __init__(self, name: str, executor: ThreadPoolExecutor):
        self._name = name
        self._executor = executor
        self._subscribers: Set[Subscriber] = set()
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return self._name

    def add_subscriber(self, subscriber: Subscriber):
        with self._lock:
            self._subscribers.add(subscriber)

    def remove_subscriber(self, subscriber: Subscriber):
        with self._lock:
            self._subscribers.discard(subscriber)

    def broadcast(self, message: Message):
        with self._lock:
            subscribers = list(self._subscribers)

        for subscriber in subscribers:
            self._executor.submit(self._deliver, subscriber, message)

    def _deliver(self, subscriber: Subscriber, message: Message):
        try:
            subscriber.on_message(message)
        except Exception as e:
            print(f"Error delivering to subscriber {subscriber.get_id()}: {e}")

class PubSubService:
    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self._topics: Dict[str, Topic] = {}
            self._lock = threading.Lock()
            self._delivery_executor = ThreadPoolExecutor()
            self._initialized = True

    @classmethod
    def get_instance(cls) -> PubSubService:
        return cls()

    def create_topic(self, name: str) -> Topic:
        with self._lock:
            if name in self._topics:
                print(f"Topic '{name}' already exists.")
                return self._topics[name]
            topic = Topic(name, self._delivery_executor)
            self._topics[name] = topic
            print(f"Topic '{name}' created.")
            return topic

    def subscribe(self, topic_name: str, subscriber: Subscriber):
        topic = self._get_topic_or_raise(topic_name)
        topic.add_subscriber(subscriber)
        print(f"Subscriber '{subscriber.get_id()}' subscribed to '{topic_name}'.")

    def unsubscribe(self, topic_name: str, subscriber: Subscriber):
        topic = self._topics.get(topic_name)
        if topic is None:
            print(f"Cannot unsubscribe: topic '{topic_name}' does not exist.")
            return
        topic.remove_subscriber(subscriber)
        print(f"Subscriber '{subscriber.get_id()}' unsubscribed from '{topic_name}'.")

    def publish(self, topic_name: str, payload: str):
        topic = self._get_topic_or_raise(topic_name)
        topic.broadcast(Message(payload))

    def _get_topic_or_raise(self, topic_name: str) -> Topic:
        topic = self._topics.get(topic_name)
        if topic is None:
            raise ValueError(f"Topic '{topic_name}' does not exist.")
        return topic

    def shutdown(self):
        self._delivery_executor.shutdown(wait=True)
        print("PubSubService shut down.")

def main():
    service = PubSubService.get_instance()

    service.create_topic("SPORTS")
    service.create_topic("TECH")
    service.create_topic("WEATHER")  # intentionally left with no subscribers

    sports_fan1 = NewsSubscriber("SportsFan1")
    sports_fan2 = NewsSubscriber("SportsFan2")
    tech_fan = NewsSubscriber("TechFan")
    tech_alert_fan = AlertSubscriber("TechAlertFan")
    general_fan = NewsSubscriber("GeneralFan")

    service.subscribe("SPORTS", sports_fan1)
    service.subscribe("SPORTS", sports_fan2)
    service.subscribe("TECH", tech_fan)
    service.subscribe("TECH", tech_alert_fan)
    service.subscribe("SPORTS", general_fan)

    print("\n--- Publishing first round ---")
    service.publish("SPORTS", "Local team wins championship!")   # -> sports_fan1, sports_fan2, general_fan
    service.publish("TECH", "New smartphone released today")     # -> tech_fan, tech_alert_fan
    service.publish("WEATHER", "Sunny skies expected tomorrow")  # -> nobody, no subscribers

    time.sleep(0.5)  # let the async deliveries print before we continue

    print("\n--- SportsFan2 unsubscribes from SPORTS ---")
    service.unsubscribe("SPORTS", sports_fan2)

    print("\n--- Publishing second round ---")
    service.publish("SPORTS", "Next match scheduled for Saturday")  # -> sports_fan1, general_fan only

    time.sleep(0.5)

    service.shutdown()


if __name__ == "__main__":
    main()