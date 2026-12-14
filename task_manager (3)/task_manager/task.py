"""The Task class and the rules that every task must follow.

Keeping validation in one place means the menu, the storage layer and
the tests all agree on what a valid task looks like.
"""

from datetime import date, datetime

# Allowed values. Order matters: it is used for status progression
# and for sorting by priority.
STATUSES = ["To Do", "In Progress", "Completed"]
PRIORITIES = ["High", "Medium", "Low"]

# Users type dates the British way, but we store them in ISO format
# (YYYY-MM-DD) because it sorts correctly as plain text in JSON.
INPUT_DATE_FORMAT = "%d/%m/%Y"
STORAGE_DATE_FORMAT = "%Y-%m-%d"

MAX_TITLE_LENGTH = 60
MAX_DESCRIPTION_LENGTH = 300


class ValidationError(ValueError):
    """Raised when a task value breaks one of the rules above."""


def validate_title(title):
    """Return a cleaned title or raise ValidationError."""
    title = title.strip()
    if not title:
        raise ValidationError("Title cannot be empty.")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValidationError(
            f"Title must be {MAX_TITLE_LENGTH} characters or fewer."
        )
    return title


def validate_description(description):
    """Return a cleaned description. An empty description is allowed."""
    description = description.strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"Description must be {MAX_DESCRIPTION_LENGTH} characters "
            "or fewer."
        )
    return description


def match_choice(value, options, label):
    """Match user input to one of the allowed options.

    Accepts the full word in any case ("high", "HIGH") or the number
    shown in the menu ("1"), so users do not have to type exactly.
    """
    value = value.strip()
    if value.isdigit() and 1 <= int(value) <= len(options):
        return options[int(value) - 1]
    for option in options:
        if option.lower() == value.lower():
            return option
    raise ValidationError(
        f"{label} must be one of: {', '.join(options)}."
    )


def parse_due_date(text, allow_past=False):
    """Turn DD/MM/YYYY text into a date object.

    Returns None when the text is blank, because a due date is optional.
    """
    text = text.strip()
    if not text:
        return None
    try:
        due = datetime.strptime(text, INPUT_DATE_FORMAT).date()
    except ValueError:
        # strptime also rejects impossible dates such as 31/02/2027.
        raise ValidationError(
            "Due date must be a real date in the format DD/MM/YYYY."
        ) from None
    if not allow_past and due < date.today():
        raise ValidationError("Due date cannot be in the past.")
    return due


class Task:
    """A single task with an ID, details, status and optional due date."""

    def __init__(self, task_id, title, description="", priority="Medium",
                 status="To Do", due_date=None, created=None,
                 completed=None):
        self.task_id = task_id
        self.title = validate_title(title)
        self.description = validate_description(description)
        self.priority = match_choice(priority, PRIORITIES, "Priority")
        self.status = match_choice(status, STATUSES, "Status")
        self.due_date = due_date
        self.created = created or date.today()
        self.completed = completed

    def is_overdue(self, today=None):
        """A task is overdue if it has a past due date and is not done."""
        today = today or date.today()
        return (self.due_date is not None
                and self.due_date < today
                and self.status != "Completed")

    def is_due_within(self, days, today=None):
        """True if the task is unfinished and due between today and
        `days` days from now. Overdue tasks are not included here,
        because they have their own category."""
        today = today or date.today()
        if self.due_date is None or self.status == "Completed":
            return False
        return 0 <= (self.due_date - today).days <= days

    def advance_status(self):
        """Move the task one step forward: To Do > In Progress > Completed."""
        position = STATUSES.index(self.status)
        if position == len(STATUSES) - 1:
            raise ValidationError("This task is already completed.")
        self.set_status(STATUSES[position + 1])

    def set_status(self, new_status):
        """Change status and keep the completed date in step with it."""
        self.status = match_choice(new_status, STATUSES, "Status")
        self.completed = date.today() if self.status == "Completed" else None

    def to_dict(self):
        """Convert to a dictionary that json.dump can write."""
        return {
            "id": self.task_id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "due_date": _date_to_text(self.due_date),
            "created": _date_to_text(self.created),
            "completed": _date_to_text(self.completed),
        }

    @classmethod
    def from_dict(cls, data):
        """Rebuild a Task from saved data.

        Raises KeyError, TypeError or ValueError if the data is damaged,
        which the storage layer catches.
        """
        return cls(
            task_id=int(data["id"]),
            title=data["title"],
            description=data.get("description", ""),
            priority=data.get("priority", "Medium"),
            status=data.get("status", "To Do"),
            due_date=_text_to_date(data.get("due_date")),
            created=_text_to_date(data.get("created")),
            completed=_text_to_date(data.get("completed")),
        )

    def due_date_display(self):
        """Due date in British format, or a dash if there is none."""
        if self.due_date is None:
            return "-"
        return self.due_date.strftime(INPUT_DATE_FORMAT)


def _date_to_text(value):
    return value.strftime(STORAGE_DATE_FORMAT) if value else None


def _text_to_date(value):
    if not value:
        return None
    return datetime.strptime(value, STORAGE_DATE_FORMAT).date()
