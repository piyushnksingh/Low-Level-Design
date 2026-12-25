from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import uuid4


# =========================================================
# 1. ENUMS
# =========================================================

class TaskStatus(Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    BLOCKED = "BLOCKED"


class TaskPriority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


# =========================================================
# 2. BASIC ENTITIES
# =========================================================

@dataclass
class User:
    name: str
    email: str
    id: str = field(default_factory=lambda: str(uuid4()))


@dataclass
class Tag:
    name: str
    id: str = field(default_factory=lambda: str(uuid4()))


@dataclass
class Comment:
    content: str
    author: User
    timestamp: datetime = field(default_factory=datetime.now)
    id: str = field(default_factory=lambda: str(uuid4()))


# =========================================================
# 3. OBSERVER PATTERN
# =========================================================

class TaskObserver(ABC):

    @abstractmethod
    def update(self, task, event: str):
        pass


class ActivityLogger(TaskObserver):

    def update(self, task, event: str):
        print(
            f"[ACTIVITY] Task: {task.title} | Event: {event}",
        )


# =========================================================
# 4. STATE PATTERN
# =========================================================

class TaskState(ABC):

    @abstractmethod
    def start(self, task):
        pass

    @abstractmethod
    def complete(self, task):
        pass

    @abstractmethod
    def block(self, task):
        pass

    @abstractmethod
    def reopen(self, task):
        pass

    @abstractmethod
    def get_state_name(self):
        pass


# TODO State
class TodoState(TaskState):

    def start(self, task):
        print("Task started")
        return task.in_progress_state

    def complete(self, task):
        print("Cannot complete a TODO task directly")
        return task.todo_state

    def block(self, task):
        print("Task blocked")
        return task.blocked_state

    def reopen(self, task):
        print("Task is already in TODO state")
        return task.todo_state

    def get_state_name(self):
        return "TODO"


# IN_PROGRESS State
class InProgressState(TaskState):

    def start(self, task):
        print("Task is already in progress")
        return task.in_progress_state

    def complete(self, task):
        print("Task completed")
        return task.done_state

    def block(self, task):
        print("Task blocked")
        return task.blocked_state

    def reopen(self, task):
        print("Task moved back to TODO")
        return task.todo_state

    def get_state_name(self):
        return "IN_PROGRESS"


# DONE State
class DoneState(TaskState):

    def start(self, task):
        print("Cannot start a completed task")
        return task.done_state

    def complete(self, task):
        print("Task is already completed")
        return task.done_state

    def block(self, task):
        print("Cannot block a completed task")
        return task.done_state

    def reopen(self, task):
        print("Task reopened")
        return task.todo_state

    def get_state_name(self):
        return "DONE"


# BLOCKED State
class BlockedState(TaskState):

    def start(self, task):
        print("Task moved to IN_PROGRESS")
        return task.in_progress_state

    def complete(self, task):
        print("Cannot complete a blocked task")
        return task.blocked_state

    def block(self, task):
        print("Task is already blocked")
        return task.blocked_state

    def reopen(self, task):
        print("Task moved back to TODO")
        return task.todo_state

    def get_state_name(self):
        return "BLOCKED"


# =========================================================
# 5. TASK CLASS - CONTEXT
# =========================================================

class Task:

    def __init__(
        self,
        title,
        description="",
        priority=TaskPriority.MEDIUM,
        due_date=None,
        assignee=None,
    ):
        self.id = str(uuid4())
        self.title = title
        self.description = description
        self.priority = priority
        self.due_date = due_date
        self.assignee = assignee

        self.comments = []
        self.tags = []
        self.subtasks = []

        # Create state objects
        self.todo_state = TodoState()
        self.in_progress_state = InProgressState()
        self.done_state = DoneState()
        self.blocked_state = BlockedState()

        # Initial state
        self.current_state = self.todo_state

        # Observer list
        self.observers = []

    @property
    def status(self):
        return self.current_state.get_state_name()

    # State pattern: delegate operations

    def start(self):
        self.current_state = self.current_state.start(self)

    def complete(self):
        self.current_state = self.current_state.complete(self)

    def block(self):
        self.current_state = self.current_state.block(self)

    def reopen(self):
        self.current_state = self.current_state.reopen(self)

    # Observer pattern

    def add_observer(self, observer):
        if observer not in self.observers:
            self.observers.append(observer)

    def remove_observer(self, observer):
        if observer in self.observers:
            self.observers.remove(observer)

    def notify_observers(self, event):
        for observer in self.observers:
            observer.update(self, event)

    # Task operations

    def assign_user(self, user):
        self.assignee = user
        self.notify_observers(f"Assigned to {user.name}")

    def add_comment(self, content, author):
        comment = Comment(content, author)
        self.comments.append(comment)

        self.notify_observers(
            f"Comment added by {author.name}",
        )

        return comment

    def add_tag(self, tag):
        if not any(existing.id == tag.id for existing in self.tags):
            self.tags.append(tag)
            self.notify_observers(f"Tag added: {tag.name}")

    def add_subtask(self, subtask):
        if subtask.id == self.id:
            raise ValueError("A task cannot be its own subtask")

        if any(t.id == subtask.id for t in self.subtasks):
            raise ValueError("Subtask already exists")

        self.subtasks.append(subtask)
        self.notify_observers(
            f"Subtask added: {subtask.title}",
        )


# =========================================================
# 6. BUILDER PATTERN
# =========================================================

class TaskBuilder:

    def __init__(self, title):
        if not title.strip():
            raise ValueError("Task title cannot be empty")

        self.title = title
        self.description = ""
        self.priority = TaskPriority.MEDIUM
        self.due_date = None
        self.assignee = None

    def with_description(self, description):
        self.description = description
        return self

    def with_priority(self, priority):
        self.priority = priority
        return self

    def with_due_date(self, due_date):
        self.due_date = due_date
        return self

    def with_assignee(self, assignee):
        self.assignee = assignee
        return self

    def build(self):
        return Task(
            title=self.title,
            description=self.description,
            priority=self.priority,
            due_date=self.due_date,
            assignee=self.assignee,
        )


# =========================================================
# 7. STRATEGY PATTERN
# =========================================================

class TaskSortStrategy(ABC):

    @abstractmethod
    def sort(self, tasks):
        pass


class SortByPriority(TaskSortStrategy):

    def sort(self, tasks):
        return sorted(
            tasks,
            key=lambda task: task.priority.value,
            reverse=True,
        )


class SortByDueDate(TaskSortStrategy):

    def sort(self, tasks):
        return sorted(
            tasks,
            key=lambda task: (
                task.due_date is None,
                task.due_date or date.max,
            ),
        )


# =========================================================
# 8. TASK LIST
# =========================================================

class TaskList:

    def __init__(self, name):
        self.id = str(uuid4())
        self.name = name
        self.tasks = {}

    def add_task(self, task):
        self.tasks[task.id] = task

    def remove_task(self, task_id):
        if task_id not in self.tasks:
            raise ValueError("Task not found")

        del self.tasks[task_id]

    def get_tasks(self):
        return list(self.tasks.values())

    def get_sorted_tasks(self, strategy):
        return strategy.sort(self.get_tasks())


# =========================================================
# 9. PROJECT
# =========================================================

class Project:

    def __init__(self, name):
        self.id = str(uuid4())
        self.name = name
        self.task_lists = {}

    def add_task_list(self, task_list):
        self.task_lists[task_list.id] = task_list

    def get_task_lists(self):
        return list(self.task_lists.values())


# =========================================================
# 10. TASK MANAGEMENT SYSTEM
# =========================================================

class TaskManagementSystem:

    def __init__(self):
        self.users = {}
        self.projects = {}

    # User operations

    def create_user(self, name, email):
        user = User(name, email)
        self.users[user.id] = user
        return user

    # Project operations

    def create_project(self, name):
        project = Project(name)
        self.projects[project.id] = project
        return project

    def _get_project(self, project_id):
        project = self.projects.get(project_id)

        if not project:
            raise ValueError("Project not found")

        return project

    def _get_task_list(self, project, task_list_id):
        task_list = project.task_lists.get(task_list_id)

        if not task_list:
            raise ValueError("Task list not found")

        return task_list

    def _get_task(self, task_id):
        for project in self.projects.values():
            for task_list in project.get_task_lists():
                if task_id in task_list.tasks:
                    return task_list.tasks[task_id]

        raise ValueError("Task not found")

    # Task list operations

    def create_task_list(self, project_id, name):
        project = self._get_project(project_id)

        task_list = TaskList(name)
        project.add_task_list(task_list)

        return task_list

    # Task operations

    def create_task(self, project_id, task_list_id, builder):
        project = self._get_project(project_id)
        task_list = self._get_task_list(project, task_list_id)

        task = builder.build()
        task_list.add_task(task)

        return task

    def assign_task(self, task_id, user_id):
        task = self._get_task(task_id)

        user = self.users.get(user_id)

        if not user:
            raise ValueError("User not found")

        task.assign_user(user)

    def filter_tasks(
        self,
        project_id,
        status=None,
        priority=None,
    ):
        project = self._get_project(project_id)

        tasks = [
            task
            for task_list in project.get_task_lists()
            for task in task_list.get_tasks()
        ]

        if status is not None:
            tasks = [
                task for task in tasks
                if task.status == status.value
            ]

        if priority is not None:
            tasks = [
                task for task in tasks
                if task.priority == priority
            ]

        return tasks

    def search_tasks(self, project_id, keyword):
        project = self._get_project(project_id)
        keyword = keyword.lower()

        return [
            task
            for task_list in project.get_task_lists()
            for task in task_list.get_tasks()
            if keyword in task.title.lower()
               or keyword in task.description.lower()
        ]


# =========================================================
# 11. MAIN - TESTING
# =========================================================

if __name__ == "__main__":

    system = TaskManagementSystem()

    # Create users
    piyush = system.create_user(
        "Piyush", "piyush@example.com",
    )

    rahul = system.create_user(
        "Rahul", "rahul@example.com",
    )

    # Create project and task list
    project = system.create_project(
        "Interview Preparation",
    )

    task_list = system.create_task_list(
        project.id, "LLD Preparation",
    )

    # Create observer
    logger = ActivityLogger()

    # Create tasks using Builder
    task1 = system.create_task(
        project.id,
        task_list.id,
        TaskBuilder("Design Task Management System")
        .with_description("Practice LLD concepts")
        .with_priority(TaskPriority.HIGH)
        .with_due_date(date(2027, 1, 10))
        .with_assignee(piyush),
    )

    task2 = system.create_task(
        project.id,
        task_list.id,
        TaskBuilder("Revise Design Patterns")
        .with_priority(TaskPriority.CRITICAL)
        .with_assignee(rahul),
    )

    # Register observers
    task1.add_observer(logger)
    task2.add_observer(logger)

    # State pattern
    print("\n--- STATE PATTERN ---")

    print("Current state:", task1.status)

    task1.start()
    print("Current state:", task1.status)

    task1.complete()
    print("Current state:", task1.status)

    task1.reopen()
    print("Current state:", task1.status)

    # Observer pattern
    print("\n--- OBSERVER PATTERN ---")

    task1.add_comment(
        "Implementation started",
        piyush,
    )

    task1.add_tag(Tag("LLD"))

    # Subtask
    subtask = TaskBuilder(
        "Implement Task class",
    ).build()

    task1.add_subtask(subtask)

    # Strategy pattern
    print("\n--- SORT BY PRIORITY ---")

    sorted_tasks = task_list.get_sorted_tasks(
        SortByPriority(),
    )

    for task in sorted_tasks:
        print(
            task.title,
            "| Priority:", task.priority.name,
            "| Status:", task.status,
        )

    print("\n--- SORT BY DUE DATE ---")

    sorted_tasks = task_list.get_sorted_tasks(
        SortByDueDate(),
    )

    for task in sorted_tasks:
        print(task.title, "| Due:", task.due_date)

    # Filtering
    print("\n--- COMPLETED TASKS ---")

    completed_tasks = system.filter_tasks(
        project.id,
        status=TaskStatus.DONE,
    )

    for task in completed_tasks:
        print(task.title)

    # Searching
    print("\n--- SEARCH TASKS ---")

    results = system.search_tasks(
        project.id,
        "design",
    )

    for task in results:
        print(task.title)
