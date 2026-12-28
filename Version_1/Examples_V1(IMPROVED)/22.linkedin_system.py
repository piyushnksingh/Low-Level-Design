
import threading
import uuid
from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import date, datetime
from enum import Enum
from typing import Dict, List, Optional, Set


# ============================================================
# 1. ENUMS
# ============================================================

class ConnectionStatus(Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


class NotificationType(Enum):
    CONNECTION_REQUEST = "CONNECTION_REQUEST"
    CONNECTION_ACCEPTED = "CONNECTION_ACCEPTED"
    POST_LIKE = "POST_LIKE"
    POST_COMMENT = "POST_COMMENT"


class JobStatus(Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


# ============================================================
# 2. NOTIFICATION
# ============================================================

class Notification:
    def __init__(self, notification_type: NotificationType, content: str):
        self.notification_id = uuid.uuid4().hex[:8]
        self.notification_type = notification_type
        self.content = content
        self.created_at = datetime.now()
        self.is_read = False

    def mark_as_read(self):
        self.is_read = True


# ============================================================
# 3. NOTIFICATION OBSERVER (OBSERVER PATTERN)
# ============================================================

class NotificationObserver(ABC):

    @abstractmethod
    def update(self, notification: Notification):
        pass


# ============================================================
# 4. EXPERIENCE, EDUCATION AND PROFILE
# ============================================================

class Experience:
    def __init__(self, title: str, company: str,
                 start_date: date, end_date: Optional[date] = None):
        self.title = title
        self.company = company
        self.start_date = start_date
        self.end_date = end_date

    def __str__(self):
        end = self.end_date.isoformat() if self.end_date else "Present"
        return f"{self.title} at {self.company} ({self.start_date} - {end})"


class Education:
    def __init__(self, school: str, degree: str,
                 start_year: int, end_year: int):
        self.school = school
        self.degree = degree
        self.start_year = start_year
        self.end_year = end_year

    def __str__(self):
        return f"{self.degree}, {self.school} ({self.start_year} - {self.end_year})"


class Profile:
    def __init__(self):
        self.headline = None
        self.summary = None
        self.skills: Set[str] = set()
        self.experiences: List[Experience] = []
        self.educations: List[Education] = []

    def display(self):
        print(f"Headline: {self.headline or 'N/A'}")
        print(f"Summary: {self.summary or 'N/A'}")
        print(f"Skills: {', '.join(sorted(self.skills)) or 'None'}")

        for exp in self.experiences:
            print(f"Experience: {exp}")

        for edu in self.educations:
            print(f"Education: {edu}")


# ============================================================
# 5. MEMBER (BUILDER PATTERN + NOTIFICATION OBSERVER)
# ============================================================

class Member(NotificationObserver):

    def __init__(self, member_id: str, name: str,
                 email: str, profile: Profile):

        self.member_id = member_id
        self.name = name
        self.email = email
        self.profile = profile

        self._connections: Set[str] = set()
        self._notifications: List[Notification] = []

        self.lock = threading.RLock()

    def update(self, notification: Notification):
        # Observer receives and stores notification.
        with self.lock:
            self._notifications.append(notification)

    def add_connection(self, member_id: str):
        with self.lock:
            self._connections.add(member_id)

    def is_connected_to(self, member_id: str) -> bool:
        with self.lock:
            return member_id in self._connections

    def get_connection_ids(self) -> Set[str]:
        with self.lock:
            return self._connections.copy()

    def view_unread_notifications(self) -> List[Notification]:
        with self.lock:
            unread = [n for n in self._notifications if not n.is_read]

            for notification in unread:
                notification.mark_as_read()

            return unread

    def display_profile(self):
        print(f"\n--- {self.name}'s Profile ---")
        self.profile.display()
        print(f"Connections: {len(self.get_connection_ids())}")

    # ---------------- BUILDER ----------------

    class Builder:

        def __init__(self, name: str, email: str):
            self._name = name
            self._email = email
            self._profile = Profile()

        def with_headline(self, headline: str):
            self._profile.headline = headline
            return self

        def with_summary(self, summary: str):
            self._profile.summary = summary
            return self

        def add_skill(self, skill: str):
            self._profile.skills.add(skill)
            return self

        def add_experience(self, experience: Experience):
            self._profile.experiences.append(experience)
            return self

        def add_education(self, education: Education):
            self._profile.educations.append(education)
            return self

        def build(self):
            # Copy profile so subsequent builder changes don't
            # modify an already-created member.
            return Member(
                uuid.uuid4().hex[:8],
                self._name,
                self._email,
                deepcopy(self._profile)
            )


# ============================================================
# 6. CONNECTION REQUEST
# ============================================================

class ConnectionRequest:

    def __init__(self, requester: Member, recipient: Member):
        self.request_id = uuid.uuid4().hex[:8]
        self.requester = requester
        self.recipient = recipient

        self.status = ConnectionStatus.PENDING
        self.requested_at = datetime.now()
        self.responded_at = None


# ============================================================
# 7. CONNECTION SERVICE
# ============================================================

class ConnectionService:

    def __init__(self):
        self._requests: Dict[str, ConnectionRequest] = {}
        self._lock = threading.RLock()

    def send_request(self, requester: Member, recipient: Member):

        with self._lock:

            if requester.member_id == recipient.member_id:
                raise ValueError("Cannot connect with yourself.")

            if requester.is_connected_to(recipient.member_id):
                raise ValueError("Already connected.")

            # Prevent duplicate pending requests in either direction.
            for request in self._requests.values():

                if request.status != ConnectionStatus.PENDING:
                    continue

                members = {
                    request.requester.member_id,
                    request.recipient.member_id
                }

                if members == {requester.member_id, recipient.member_id}:
                    raise ValueError("Connection request already pending.")

            request = ConnectionRequest(requester, recipient)
            self._requests[request.request_id] = request

        # Notify recipient outside the service lock.
        recipient.update(Notification(
            NotificationType.CONNECTION_REQUEST,
            f"{requester.name} sent you a connection request."
        ))

        return request

    def _get_request(self, request_id: str) -> ConnectionRequest:
        request = self._requests.get(request_id)

        if request is None:
            raise ValueError("Connection request not found.")

        return request

    def accept_request(self, responder_id: str, request_id: str):

        with self._lock:

            request = self._get_request(request_id)

            if request.status != ConnectionStatus.PENDING:
                raise ValueError("Request already handled.")

            if request.recipient.member_id != responder_id:
                raise PermissionError("Only recipient can accept.")

            # Always acquire member locks in the same order.
            first, second = sorted(
                [request.requester, request.recipient],
                key=lambda member: member.member_id
            )

            with first.lock:
                with second.lock:
                    request.requester._connections.add(
                        request.recipient.member_id
                    )
                    request.recipient._connections.add(
                        request.requester.member_id
                    )

            request.status = ConnectionStatus.ACCEPTED
            request.responded_at = datetime.now()

        request.requester.update(Notification(
            NotificationType.CONNECTION_ACCEPTED,
            f"{request.recipient.name} accepted your connection request."
        ))

    def reject_request(self, responder_id: str, request_id: str):

        with self._lock:

            request = self._get_request(request_id)

            if request.status != ConnectionStatus.PENDING:
                raise ValueError("Request already handled.")

            if request.recipient.member_id != responder_id:
                raise PermissionError("Only recipient can reject.")

            request.status = ConnectionStatus.REJECTED
            request.responded_at = datetime.now()

    def withdraw_request(self, requester_id: str, request_id: str):

        with self._lock:

            request = self._get_request(request_id)

            if request.status != ConnectionStatus.PENDING:
                raise ValueError("Request already handled.")

            if request.requester.member_id != requester_id:
                raise PermissionError("Only requester can withdraw.")

            request.status = ConnectionStatus.WITHDRAWN
            request.responded_at = datetime.now()


# ============================================================
# 8. POST AND COMMENT
# ============================================================


from abc import ABC
from datetime import datetime
import uuid
import threading
from typing import Set, List


# Common parent class for textual content.
class Content(ABC):

    def __init__(self, author: Member, content: str):
        self.author = author
        self.content = content
        self.created_at = datetime.now()


class Comment(Content):

    def __init__(self, author: Member, content: str):
        super().__init__(author, content)


class Post(Content):

    def __init__(self, author: Member, content: str):
        super().__init__(author, content)

        self.post_id = uuid.uuid4().hex[:8]
        self._likes: Set[str] = set()
        self._comments: List[Comment] = []
        self._lock = threading.Lock()

    def add_like(self, member: Member) -> bool:
        with self._lock:
            if member.member_id in self._likes:
                return False

            self._likes.add(member.member_id)

        if member.member_id != self.author.member_id:
            self.author.update(Notification(
                NotificationType.POST_LIKE,
                f"{member.name} liked your post."
            ))

        return True

    def add_comment(self, author: Member, content: str) -> Comment:
        comment = Comment(author, content)

        with self._lock:
            self._comments.append(comment)

        if author.member_id != self.author.member_id:
            self.author.update(Notification(
                NotificationType.POST_COMMENT,
                f"{author.name} commented on your post."
            ))

        return comment

    def like_count(self):
        with self._lock:
            return len(self._likes)

    def comment_count(self):
        with self._lock:
            return len(self._comments)

    def get_comments(self):
        with self._lock:
            return self._comments.copy()


# ============================================================
# 9. FEED SORTING STRATEGY (STRATEGY PATTERN)
# ============================================================

class FeedSortingStrategy(ABC):

    @abstractmethod
    def sort(self, posts: List[Post]) -> List[Post]:
        pass


class ChronologicalSortStrategy(FeedSortingStrategy):

    def sort(self, posts: List[Post]) -> List[Post]:
        return sorted(
            posts,
            key=lambda post: post.created_at,
            reverse=True
        )


# ============================================================
# 10. JOB POSTING
# ============================================================

class JobPosting:

    def __init__(self, poster: Member, title: str,
                 description: str, location: str):

        self.job_id = uuid.uuid4().hex[:8]
        self.poster = poster
        self.title = title
        self.description = description
        self.location = location

        self.status = JobStatus.OPEN

        self._applicants: Dict[str, Member] = {}
        self._lock = threading.Lock()

    def apply(self, applicant: Member) -> bool:

        with self._lock:

            if self.status != JobStatus.OPEN:
                return False

            if applicant.member_id in self._applicants:
                return False

            self._applicants[applicant.member_id] = applicant
            return True

    def close(self):

        with self._lock:
            self.status = JobStatus.CLOSED

    def get_applicants(self) -> List[Member]:

        with self._lock:
            return list(self._applicants.values())


# ============================================================
# 11. LINKEDIN SYSTEM (FACADE)
# ============================================================

class LinkedInSystem:

    def __init__(self):

        self._members: Dict[str, Member] = {}
        self._posts: Dict[str, Post] = {}
        self._jobs: Dict[str, JobPosting] = {}

        self.connections = ConnectionService()

        self._feed_strategy: FeedSortingStrategy = (
            ChronologicalSortStrategy()
        )

        self._lock = threading.RLock()

    def register_member(self, member: Member):

        with self._lock:

            if member.member_id in self._members:
                raise ValueError("Member already registered.")

            if any(
                existing.email.casefold() == member.email.casefold()
                for existing in self._members.values()
            ):
                raise ValueError("Email already registered.")

            self._members[member.member_id] = member

    def _get_member(self, member_id: str) -> Member:

        with self._lock:
            member = self._members.get(member_id)

        if member is None:
            raise ValueError(f"Unknown member: {member_id}")

        return member

    def search_members_by_name(self, query: str) -> List[Member]:

        with self._lock:
            members = list(self._members.values())

        return [
            member for member in members
            if query.casefold() in member.name.casefold()
        ]

    def create_post(self, member_id: str, content: str) -> Post:

        author = self._get_member(member_id)
        post = Post(author, content)

        with self._lock:
            self._posts[post.post_id] = post

        return post

    def get_news_feed(self, member_id: str) -> List[Post]:

        member = self._get_member(member_id)

        # Include own posts and connection posts.
        author_ids = member.get_connection_ids() | {member_id}

        with self._lock:
            posts = [
                post for post in self._posts.values()
                if post.author.member_id in author_ids
            ]

            strategy = self._feed_strategy

        return strategy.sort(posts)

    def set_feed_strategy(self, strategy: FeedSortingStrategy):

        self._feed_strategy = strategy

    def post_job(self, member_id: str, title: str,
                 description: str, location: str) -> JobPosting:

        poster = self._get_member(member_id)

        job = JobPosting(poster, title, description, location)

        with self._lock:
            self._jobs[job.job_id] = job

        return job

    def apply_to_job(self, member_id: str, job_id: str) -> bool:

        applicant = self._get_member(member_id)

        with self._lock:
            job = self._jobs.get(job_id)

        if job is None:
            raise ValueError(f"Unknown job: {job_id}")

        return job.apply(applicant)

    def search_jobs(self, title_query: str = "",
                    location_query: str = "") -> List[JobPosting]:

        with self._lock:
            jobs = list(self._jobs.values())

        return [
            job for job in jobs
            if job.status == JobStatus.OPEN
            and title_query.casefold() in job.title.casefold()
            and location_query.casefold() in job.location.casefold()
        ]


# ============================================================
# 12. DEMO
# ============================================================

def main():

    linkedin = LinkedInSystem()

    # Create members using Builder.
    alice = (
        Member.Builder("Alice", "alice@email.com")
        .with_headline("Senior Software Engineer")
        .with_summary("Building distributed systems.")
        .add_skill("Python")
        .add_skill("Distributed Systems")
        .add_experience(
            Experience("SWE", "Google", date(2020, 1, 1))
        )
        .add_education(
            Education("Princeton", "BS CS", 2016, 2020)
        )
        .build()
    )

    bob = (
        Member.Builder("Bob", "bob@email.com")
        .add_skill("Java")
        .build()
    )

    charlie = Member.Builder(
        "Charlie", "charlie@email.com"
    ).build()

    for member in [alice, bob, charlie]:
        linkedin.register_member(member)

    # 1. Display profile.
    print("\n=== PROFILE ===")
    alice.display_profile()

    # 2. Connection lifecycle.
    print("\n=== CONNECTIONS ===")

    request = linkedin.connections.send_request(alice, bob)

    linkedin.connections.accept_request(
        bob.member_id, request.request_id
    )

    print("Alice and Bob connected:",
          alice.is_connected_to(bob.member_id))

    # 3. Create posts and generate feed.
    print("\n=== NEWS FEED ===")

    linkedin.create_post(alice.member_id, "My first post!")
    linkedin.create_post(bob.member_id, "Excited about my new project!")
    linkedin.create_post(charlie.member_id, "Hello LinkedIn!")

    feed = linkedin.get_news_feed(alice.member_id)

    for post in feed:
        print(post.author.name, ":", post.content)

    # 4. Like and comment.
    print("\n=== POST INTERACTIONS ===")

    bob_post = next(
        post for post in feed
        if post.author.member_id == bob.member_id
    )

    bob_post.add_like(alice)
    bob_post.add_comment(alice, "Congratulations!")

    print("Likes:", bob_post.like_count())
    print("Comments:", bob_post.comment_count())

    # 5. Notifications.
    print("\n=== NOTIFICATIONS ===")

    for notification in bob.view_unread_notifications():
        print(notification.notification_type.value,
              notification.content)

    # 6. Job posting and application.
    print("\n=== JOB POSTING ===")

    job = linkedin.post_job(
        alice.member_id,
        "Backend Engineer",
        "Python and distributed systems",
        "Hyderabad"
    )

    print("Bob applies:",
          linkedin.apply_to_job(bob.member_id, job.job_id))

    print("Bob applies again:",
          linkedin.apply_to_job(bob.member_id, job.job_id))

    print("Applicants:",
          [member.name for member in job.get_applicants()])


if __name__ == "__main__":
    main()
