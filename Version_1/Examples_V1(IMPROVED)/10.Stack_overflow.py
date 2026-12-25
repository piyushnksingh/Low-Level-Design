


import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set


# ----------------------------------------------------------------------------
# 1-2. Enums
# ----------------------------------------------------------------------------

class VoteType(Enum):
    UPVOTE = "UPVOTE"
    DOWNVOTE = "DOWNVOTE"


class EventType(Enum):
    UPVOTE_QUESTION = "UPVOTE_QUESTION"
    DOWNVOTE_QUESTION = "DOWNVOTE_QUESTION"
    UPVOTE_ANSWER = "UPVOTE_ANSWER"
    DOWNVOTE_ANSWER = "DOWNVOTE_ANSWER"
    ACCEPT_ANSWER = "ACCEPT_ANSWER"


# ----------------------------------------------------------------------------
# 3. User
# ----------------------------------------------------------------------------

class User:
    def __init__(self, name: str):
        self.id = str(uuid.uuid4())
        self.name = name
        self.reputation = 0

    def update_reputation(self, change: int):
        self.reputation += change


# ----------------------------------------------------------------------------
# 4. Tag
# ----------------------------------------------------------------------------

class Tag:
    def __init__(self, name: str):
        self.name = name

    def __eq__(self, other):
        return (
            isinstance(other, Tag)
            and self.name.lower() == other.name.lower()
        )

    def __hash__(self):
        return hash(self.name.lower())


# ----------------------------------------------------------------------------
# 5. Event
# ----------------------------------------------------------------------------

class Event:
    def __init__(
        self,
        event_type: EventType,
        actor: User,
        target_post: "Post",
        reversal: bool = False
    ):
        self.type = event_type
        self.actor = actor
        self.target_post = target_post
        self.reversal = reversal


# ----------------------------------------------------------------------------
# 6. PostObserver
# ----------------------------------------------------------------------------

class PostObserver(ABC):

    @abstractmethod
    def on_post_event(self, event: Event):
        pass


# ----------------------------------------------------------------------------
# 7. Content
# ----------------------------------------------------------------------------

class Content(ABC):
    def __init__(self, body: str, author: User):
        self.id = str(uuid.uuid4())
        self.body = body
        self.author = author
        self.creation_time = datetime.now()


# ----------------------------------------------------------------------------
# 8. Post
# ----------------------------------------------------------------------------

class Post(Content):

    def __init__(self, body: str, author: User):
        super().__init__(body, author)

        self.vote_count = 0
        self.voters: Dict[str, VoteType] = {}
        self.comments: List["Comment"] = []
        self.observers: List[PostObserver] = []

    def add_observer(self, observer: PostObserver):
        self.observers.append(observer)

    def notify_observers(self, event: Event):
        for observer in self.observers:
            observer.on_post_event(event)

    def add_comment(self, comment: "Comment"):
        self.comments.append(comment)

    def get_comments(self) -> List["Comment"]:
        return self.comments.copy()

    @abstractmethod
    def get_vote_event_type(self, vote_type: VoteType) -> EventType:
        pass

    def vote(self, user: User, vote_type: VoteType):

        # Users cannot vote on their own posts
        if user.id == self.author.id:
            return

        existing_vote = self.voters.get(user.id)

        # Prevent duplicate voting
        if existing_vote == vote_type:
            return

        # Reverse the previous vote if the user changes their vote
        if existing_vote is not None:

            self.vote_count += (
                -1 if existing_vote == VoteType.UPVOTE else 1
            )

            self.notify_observers(
                Event(
                    self.get_vote_event_type(existing_vote),
                    user,
                    self,
                    reversal=True
                )
            )

        # Apply the new vote
        self.vote_count += (
            1 if vote_type == VoteType.UPVOTE else -1
        )

        self.voters[user.id] = vote_type

        self.notify_observers(
            Event(
                self.get_vote_event_type(vote_type),
                user,
                self
            )
        )


# ----------------------------------------------------------------------------
# 9. Comment
# ----------------------------------------------------------------------------

class Comment(Content):
    pass


# ----------------------------------------------------------------------------
# 10. Question
# ----------------------------------------------------------------------------

class Question(Post):

    def __init__(
        self,
        title: str,
        body: str,
        author: User,
        tags: Set[Tag]
    ):
        super().__init__(body, author)

        self.title = title
        self.tags = tags
        self.answers: List["Answer"] = []
        self.accepted_answer: Optional["Answer"] = None

    def get_vote_event_type(self, vote_type: VoteType) -> EventType:
        return (
            EventType.UPVOTE_QUESTION
            if vote_type == VoteType.UPVOTE
            else EventType.DOWNVOTE_QUESTION
        )

    def add_answer(self, answer: "Answer"):
        self.answers.append(answer)

    def get_answers(self) -> List["Answer"]:
        return self.answers.copy()

    def accept_answer(self, answer: "Answer"):

        if self.accepted_answer is not None:
            raise ValueError("An answer has already been accepted")

        if answer not in self.answers:
            raise ValueError("Answer does not belong to this question")

        self.accepted_answer = answer
        answer.set_accepted(True)

        # Notify observers of the accepted answer
        answer.notify_observers(
            Event(
                EventType.ACCEPT_ANSWER,
                self.author,
                answer
            )
        )


# ----------------------------------------------------------------------------
# 11. Answer
# ----------------------------------------------------------------------------

class Answer(Post):

    def __init__(self, body: str, author: User):
        super().__init__(body, author)
        self.is_accepted = False

    def get_vote_event_type(self, vote_type: VoteType) -> EventType:
        return (
            EventType.UPVOTE_ANSWER
            if vote_type == VoteType.UPVOTE
            else EventType.DOWNVOTE_ANSWER
        )

    def set_accepted(self, accepted: bool):
        self.is_accepted = accepted


# ----------------------------------------------------------------------------
# 12. ReputationManager - Observer
# ----------------------------------------------------------------------------

class ReputationManager(PostObserver):

    QUESTION_UPVOTE_REP = 5
    ANSWER_UPVOTE_REP = 10
    ACCEPTED_ANSWER_REP = 15

    AUTHOR_DOWNVOTE_PENALTY = -2
    VOTER_DOWNVOTE_PENALTY = -1

    def on_post_event(self, event: Event):

        sign = -1 if event.reversal else 1
        post_author = event.target_post.author

        if event.type == EventType.UPVOTE_QUESTION:
            post_author.update_reputation(
                sign * self.QUESTION_UPVOTE_REP
            )

        elif event.type == EventType.DOWNVOTE_QUESTION:
            post_author.update_reputation(
                sign * self.AUTHOR_DOWNVOTE_PENALTY
            )
            event.actor.update_reputation(
                sign * self.VOTER_DOWNVOTE_PENALTY
            )

        elif event.type == EventType.UPVOTE_ANSWER:
            post_author.update_reputation(
                sign * self.ANSWER_UPVOTE_REP
            )

        elif event.type == EventType.DOWNVOTE_ANSWER:
            post_author.update_reputation(
                sign * self.AUTHOR_DOWNVOTE_PENALTY
            )
            event.actor.update_reputation(
                sign * self.VOTER_DOWNVOTE_PENALTY
            )

        elif event.type == EventType.ACCEPT_ANSWER:
            post_author.update_reputation(
                sign * self.ACCEPTED_ANSWER_REP
            )


# ----------------------------------------------------------------------------
# 13. SearchStrategy
# ----------------------------------------------------------------------------

class SearchStrategy(ABC):

    @abstractmethod
    def filter(self, questions: List[Question]) -> List[Question]:
        pass


# ----------------------------------------------------------------------------
# 14. KeywordSearchStrategy
# ----------------------------------------------------------------------------

class KeywordSearchStrategy(SearchStrategy):

    def __init__(self, keyword: str):
        self.keyword = keyword.lower()

    def filter(self, questions: List[Question]) -> List[Question]:

        return [
            question
            for question in questions
            if self.keyword in question.title.lower()
            or self.keyword in question.body.lower()
        ]


# ----------------------------------------------------------------------------
# 15. TagSearchStrategy
# ----------------------------------------------------------------------------

class TagSearchStrategy(SearchStrategy):

    def __init__(self, tag_name: str):
        self.tag = Tag(tag_name)

    def filter(self, questions: List[Question]):

        return [
            question
            for question in questions
            if self.tag in question.tags
        ]


# ----------------------------------------------------------------------------
# 16. StackOverflowService - Facade
# ----------------------------------------------------------------------------

class StackOverflowService:

    def __init__(self):
        self.users: Dict[str, User] = {}
        self.questions: Dict[str, Question] = {}
        self.answers: Dict[str, Answer] = {}

        self.reputation_manager = ReputationManager()

    # ------------------------------------------------------------------------
    # User operations
    # ------------------------------------------------------------------------

    def create_user(self, name: str) -> User:

        user = User(name)
        self.users[user.id] = user

        return user

    def get_user(self, user_id: str) -> User:
        return self.users[user_id]

    # ------------------------------------------------------------------------
    # Question operations
    # ------------------------------------------------------------------------

    def post_question(
        self,
        user_id: str,
        title: str,
        body: str,
        tag_names: List[str]
    ) -> Question:

        author = self.users[user_id]
        tags = {Tag(name) for name in tag_names}

        question = Question(title, body, author, tags)

        question.add_observer(self.reputation_manager)

        self.questions[question.id] = question

        return question

    # ------------------------------------------------------------------------
    # Answer operations
    # ------------------------------------------------------------------------

    def post_answer(
        self,
        user_id: str,
        question_id: str,
        body: str
    ) -> Answer:

        author = self.users[user_id]
        question = self.questions[question_id]

        answer = Answer(body, author)

        answer.add_observer(self.reputation_manager)

        question.add_answer(answer)
        self.answers[answer.id] = answer

        return answer

    def accept_answer(
        self,
        user_id: str,
        question_id: str,
        answer_id: str
    ):

        question = self.questions[question_id]
        answer = self.answers[answer_id]

        # Only the question author can accept an answer
        if question.author.id != user_id:
            raise PermissionError(
                "Only the question author can accept an answer"
            )

        question.accept_answer(answer)

    # ------------------------------------------------------------------------
    # Comment operations
    # ------------------------------------------------------------------------

    def add_comment(
        self,
        user_id: str,
        post_id: str,
        body: str
    ) -> Comment:

        author = self.users[user_id]
        post = self._find_post_by_id(post_id)

        comment = Comment(body, author)
        post.add_comment(comment)

        return comment

    # ------------------------------------------------------------------------
    # Voting operations
    # ------------------------------------------------------------------------

    def vote_on_post(
        self,
        user_id: str,
        post_id: str,
        vote_type: VoteType
    ):

        user = self.users[user_id]
        post = self._find_post_by_id(post_id)

        post.vote(user, vote_type)

    # ------------------------------------------------------------------------
    # Search operations - Strategy Pattern
    # ------------------------------------------------------------------------

    def search_questions(
        self,
        strategies: List[SearchStrategy]
    ) -> List[Question]:

        results = list(self.questions.values())

        for strategy in strategies:
            results = strategy.filter(results)

        return results

    # ------------------------------------------------------------------------
    # Helper
    # ------------------------------------------------------------------------

    def _find_post_by_id(self, post_id: str) -> Post:

        if post_id in self.questions:
            return self.questions[post_id]

        if post_id in self.answers:
            return self.answers[post_id]

        raise KeyError(f"Post not found: {post_id}")


# ----------------------------------------------------------------------------
# 17. Demo
# ----------------------------------------------------------------------------

def main():

    service = StackOverflowService()

    # Create users
    alice = service.create_user("Alice")
    bob = service.create_user("Bob")
    carol = service.create_user("Carol")

    # Create question
    question = service.post_question(
        alice.id,
        "How does Python's GIL work?",
        "I keep hearing threads don't run in parallel in Python. Why?",
        ["python", "concurrency"]
    )

    # Create answer
    answer = service.post_answer(
        bob.id,
        question.id,
        "The GIL ensures only one thread executes Python bytecode at a time."
    )

    # Add comment
    service.add_comment(
        carol.id,
        question.id,
        "Great question!"
    )

    # Vote on answer
    service.vote_on_post(
        carol.id,
        answer.id,
        VoteType.UPVOTE
    )

    service.vote_on_post(
        alice.id,
        answer.id,
        VoteType.UPVOTE
    )

    # Change vote
    service.vote_on_post(
        carol.id,
        question.id,
        VoteType.DOWNVOTE
    )

    service.vote_on_post(
        carol.id,
        question.id,
        VoteType.UPVOTE
    )

    # Accept answer
    service.accept_answer(
        alice.id,
        question.id,
        answer.id
    )

    # Display reputation
    print(f"Alice reputation: {alice.reputation}")
    print(f"Bob reputation:   {bob.reputation}")
    print(f"Carol reputation: {carol.reputation}")

    # Search by keyword
    print("\nSearch by keyword:")

    results = service.search_questions([
        KeywordSearchStrategy("python")
    ])

    for q in results:
        print(q.title)

    # Search by tag
    print("\nSearch by tag:")

    results = service.search_questions([
        TagSearchStrategy("concurrency")
    ])

    for q in results:
        print(q.title)

    # Combine strategies: keyword AND tag
    print("\nSearch by keyword AND tag:")

    results = service.search_questions([
        KeywordSearchStrategy("python"),
        TagSearchStrategy("concurrency")
    ])

    for q in results:
        print(q.title)


if __name__ == "__main__":
    main()