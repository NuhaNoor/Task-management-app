"""TaskManager holds the list of tasks and every operation on it.

It knows nothing about menus or printing. That separation means the
same logic can be tested directly, without typing into a menu.
"""

from datetime import date

from storage import load_tasks, save_tasks
from task import (PRIORITIES, STATUSES, Task, ValidationError,
                  match_choice, validate_description, validate_title)


class TaskNotFoundError(LookupError):
    """Raised when no task has the requested ID."""


class TaskManager:
    """Create, read, update and delete tasks, and save after each change."""

    def __init__(self, path):
        self.path = path
        self.tasks, self.load_warning = load_tasks(path)

    # ----- Create -----

    def add_task(self, title, description="", priority="Medium",
                 due_date=None):
        """Create a new task, save it and return it."""
        task = Task(self._next_id(), title, description, priority,
                    "To Do", due_date)
        self.tasks.append(task)
        self.save()
        return task

    def _next_id(self):
        # Use one more than the highest ID currently in the list. This
        # keeps IDs unique without storing a separate counter. Gaps left
        # by deleted tasks are not refilled.
        return max((task.task_id for task in self.tasks), default=0) + 1

    # ----- Read -----

    def get_task(self, task_id):
        """Return the task with this ID or raise TaskNotFoundError."""
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        raise TaskNotFoundError(f"No task found with ID {task_id}.")

    def search(self, keyword):
        """Tasks whose title or description contains the keyword."""
        keyword = keyword.strip().lower()
        if not keyword:
            raise ValidationError("Please enter something to search for.")
        return [task for task in self.tasks
                if keyword in task.title.lower()
                or keyword in task.description.lower()]

    def filter_tasks(self, status=None, priority=None, overdue_only=False,
                     due_within_days=None):
        """Tasks matching every filter given. None means 'any'.

        Filters combine, so "High priority AND due this week" works.
        """
        results = self.tasks
        if status:
            results = [t for t in results if t.status == status]
        if priority:
            results = [t for t in results if t.priority == priority]
        if overdue_only:
            results = [t for t in results if t.is_overdue()]
        if due_within_days is not None:
            results = [t for t in results if t.is_due_within(due_within_days)]
        return list(results)

    def focus_list(self, days=7):
        """Group unfinished tasks by how soon they need attention.

        This answers the question "what should I do next?" instead of
        just listing everything.
        """
        open_tasks = [t for t in self.tasks if t.status != "Completed"]
        overdue = [t for t in open_tasks if t.is_overdue()]
        due_soon = [t for t in open_tasks if t.is_due_within(days)]
        # High-priority work with no deadline can still be urgent.
        high_undated = [t for t in open_tasks
                        if t.due_date is None and t.priority == "High"]
        return {
            "overdue": self.sort_tasks(overdue, "urgency"),
            "due_soon": self.sort_tasks(due_soon, "urgency"),
            "high_no_date": self.sort_tasks(high_undated, "urgency"),
        }

    @staticmethod
    def sort_tasks(tasks, sort_by="urgency"):
        """Return a sorted copy of tasks.

        "urgency" is the default view and works in four bands:
          1. overdue tasks
          2. tasks due within the next 7 days, nearest first
          3. everything else, highest priority first
          4. completed tasks
        A deadline only outranks priority when it is close. A task due
        in six months should not jump above important work.
        """
        if sort_by == "urgency":
            return sorted(tasks, key=_urgency_key)
        if sort_by == "due_date":
            return sorted(tasks, key=lambda t: (t.due_date is None,
                                                t.due_date or date.max,
                                                t.task_id))
        if sort_by == "priority":
            return sorted(tasks, key=lambda t: (PRIORITIES.index(t.priority),
                                                t.task_id))
        if sort_by == "status":
            return sorted(tasks, key=lambda t: (STATUSES.index(t.status),
                                                t.task_id))
        return sorted(tasks, key=lambda t: t.task_id)

    def summary(self):
        """Counts used for the progress overview."""
        total = len(self.tasks)
        counts = {status: 0 for status in STATUSES}
        for task in self.tasks:
            counts[task.status] += 1
        overdue = sum(1 for task in self.tasks if task.is_overdue())
        percent = round(counts["Completed"] / total * 100) if total else 0
        return {"total": total, "by_status": counts,
                "overdue": overdue, "percent_complete": percent}

    # ----- Update -----

    def update_task(self, task_id, **changes):
        """Change any of title, description, priority or due_date.

        Every new value is validated before any are applied, so one bad
        value leaves the whole task untouched.
        """
        task = self.get_task(task_id)
        validators = {
            "title": validate_title,
            "description": validate_description,
            "priority": lambda v: match_choice(v, PRIORITIES, "Priority"),
            "due_date": lambda v: v,  # already parsed by the menu
        }
        unknown = set(changes) - set(validators)
        if unknown:
            raise ValidationError(f"Cannot update: {', '.join(unknown)}")

        # Step 1: check everything. Step 2: apply everything.
        checked = {field: validators[field](value)
                   for field, value in changes.items()}
        for field, value in checked.items():
            setattr(task, field, value)
        self.save()
        return task

    def advance_status(self, task_id):
        """Move a task to its next status and return it."""
        task = self.get_task(task_id)
        task.advance_status()
        self.save()
        return task

    def set_status(self, task_id, status):
        """Set a task to a specific status, for example to reopen it."""
        task = self.get_task(task_id)
        task.set_status(status)
        self.save()
        return task

    # ----- Delete -----

    def delete_task(self, task_id):
        """Remove a task and return it so the menu can confirm."""
        task = self.get_task(task_id)
        self.tasks.remove(task)
        self.save()
        return task

    def title_exists(self, title, ignore_id=None):
        """True if another task already has this title (any case)."""
        return any(t.title.lower() == title.strip().lower()
                   and t.task_id != ignore_id for t in self.tasks)

    def clear_completed(self):
        """Delete every completed task and return how many went."""
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t.status != "Completed"]
        removed = before - len(self.tasks)
        if removed:
            self.save()
        return removed

    # ----- Storage -----

    def save(self):
        save_tasks(self.path, self.tasks)


# How many days ahead a deadline starts to outrank priority.
URGENT_WINDOW_DAYS = 7


def _urgency_key(task):
    """Sort key for the urgency order. Lower values come first."""
    if task.status == "Completed":
        band = 3
    elif task.is_overdue():
        band = 0
    elif task.is_due_within(URGENT_WINDOW_DAYS):
        band = 1
    else:
        band = 2

    priority = PRIORITIES.index(task.priority)
    due = task.due_date or date.max  # no date sorts after any date
    if band in (0, 1):
        # Close deadlines: nearest date first, priority breaks ties.
        return (band, due, priority, task.task_id)
    # Otherwise: most important first, then earliest date.
    return (band, priority, due, task.task_id)
