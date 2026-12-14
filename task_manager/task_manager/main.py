"""Command-line interface for the Task Management System.

Run with:  python main.py
This file only deals with talking to the user. All task logic lives in
manager.py, and all saving and loading lives in storage.py.
"""

import os
import sys

from manager import TaskManager, TaskNotFoundError
from storage import StorageError
from task import (MAX_DESCRIPTION_LENGTH, MAX_TITLE_LENGTH, PRIORITIES,
                  STATUSES, ValidationError, match_choice, parse_due_date,
                  validate_description, validate_title)

# Save next to this file so it works whichever folder you run it from.
# Some online editors do not set __file__, so fall back to the current
# folder in that case instead of crashing.
try:
    DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "tasks.json")
except NameError:
    DATA_FILE = "tasks.json"

MENU = """
========== TASK MANAGER ==========
 1. Add a task
 2. View all tasks
 3. View task details
 4. Update a task
 5. Move task to next status
 6. Change task status
 7. Delete a task
 8. Search tasks
 9. Filter and sort tasks
10. Progress summary
11. Clear completed tasks
 0. Save and exit
=================================="""


# ---------- Input helpers ----------
# Each helper keeps asking until it gets a valid answer, so a typing
# mistake never crashes the program or sends the user back to the menu.

def ask(prompt):
    """input() with surrounding spaces removed."""
    return input(prompt).strip()


def ask_valid(prompt, check):
    """Ask repeatedly until check(answer) succeeds, then return the result."""
    while True:
        try:
            return check(ask(prompt))
        except ValidationError as error:
            print(f"  ! {error}")


def ask_task_id(manager):
    """Ask for a task ID and return the matching task, or None to cancel."""
    while True:
        answer = ask("Enter task ID (or press Enter to cancel): ")
        if not answer:
            return None
        if not answer.isdigit():
            print("  ! The ID must be a whole number, for example 3.")
            continue
        try:
            return manager.get_task(int(answer))
        except TaskNotFoundError as error:
            print(f"  ! {error}")


def ask_choice(label, options, allow_blank=False):
    """Show numbered options and return the one chosen."""
    numbered = "  ".join(f"{i}) {opt}" for i, opt in enumerate(options, 1))
    blank_hint = " (Enter to skip)" if allow_blank else ""
    while True:
        answer = ask(f"{label}: {numbered}{blank_hint}\n> ")
        if allow_blank and not answer:
            return None
        try:
            return match_choice(answer, options, label)
        except ValidationError as error:
            print(f"  ! {error}")


def confirm(prompt):
    """Return True only for a clear yes."""
    while True:
        answer = ask(f"{prompt} (y/n): ").lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  ! Please type y or n.")


# ---------- Display helpers ----------

def show_table(tasks, heading="Tasks"):
    """Print tasks as a simple aligned table."""
    print(f"\n--- {heading} ({len(tasks)}) ---")
    if not tasks:
        print("No tasks to show.")
        return
    print(f"{'ID':<4}{'Title':<32}{'Priority':<10}{'Status':<13}{'Due':<11}")
    print("-" * 70)
    for task in tasks:
        title = task.title
        if len(title) > 30:
            title = title[:27] + "..."
        flag = "  OVERDUE" if task.is_overdue() else ""
        print(f"{task.task_id:<4}{title:<32}{task.priority:<10}"
              f"{task.status:<13}{task.due_date_display():<11}{flag}")


def show_details(task):
    """Print every field of one task."""
    print(f"\n--- Task {task.task_id} ---")
    print(f"Title:       {task.title}")
    print(f"Description: {task.description or '(none)'}")
    print(f"Priority:    {task.priority}")
    print(f"Status:      {task.status}")
    print(f"Due date:    {task.due_date_display()}"
          f"{'  (OVERDUE)' if task.is_overdue() else ''}")
    print(f"Created:     {task.created.strftime('%d/%m/%Y')}")
    if task.completed:
        print(f"Completed:   {task.completed.strftime('%d/%m/%Y')}")


# ---------- Menu actions ----------

def add_task(manager):
    print("\n--- Add a task ---")
    title = ask_valid(f"Title (max {MAX_TITLE_LENGTH} characters): ",
                      validate_title)
    description = ask_valid(
        f"Description (optional, max {MAX_DESCRIPTION_LENGTH}): ",
        validate_description)
    priority = ask_choice("Priority", PRIORITIES)
    due = ask_valid("Due date DD/MM/YYYY (optional): ", parse_due_date)
    task = manager.add_task(title, description, priority, due)
    print(f"\nDone: Task {task.task_id} '{task.title}' added.")


def view_all(manager):
    show_table(manager.sort_tasks(manager.tasks, "id"), "All tasks")


def view_details(manager):
    task = ask_task_id(manager)
    if task:
        show_details(task)


def update_task(manager):
    task = ask_task_id(manager)
    if not task:
        return
    show_details(task)
    print("\nPress Enter on any field to keep its current value.")
    changes = {}

    title = ask("New title: ")
    if title:
        changes["title"] = title
    description = ask("New description (type - to clear it): ")
    if description == "-":
        changes["description"] = ""
    elif description:
        changes["description"] = description
    priority = ask_choice("New priority", PRIORITIES, allow_blank=True)
    if priority:
        changes["priority"] = priority
    due = ask("New due date DD/MM/YYYY (type - to remove it): ")
    if due == "-":
        changes["due_date"] = None
    elif due:
        try:
            changes["due_date"] = parse_due_date(due)
        except ValidationError as error:
            print(f"  ! {error} Due date not changed.")

    if not changes:
        print("Nothing changed.")
        return
    manager.update_task(task.task_id, **changes)
    print(f"\nDone: Task {task.task_id} updated.")


def advance_status(manager):
    task = ask_task_id(manager)
    if task:
        old = task.status
        manager.advance_status(task.task_id)
        print(f"Done: Task {task.task_id} moved from {old} to {task.status}.")


def change_status(manager):
    task = ask_task_id(manager)
    if task:
        print(f"Current status: {task.status}")
        new = ask_choice("New status", STATUSES)
        manager.set_status(task.task_id, new)
        print(f"Done: Task {task.task_id} is now {task.status}.")


def delete_task(manager):
    task = ask_task_id(manager)
    if task and confirm(f"Delete task {task.task_id} '{task.title}'?"):
        manager.delete_task(task.task_id)
        print(f"Done: Task {task.task_id} deleted.")
    elif task:
        print("Delete cancelled.")


def search_tasks(manager):
    keyword = ask("Search title and description for: ")
    try:
        results = manager.search(keyword)
    except ValidationError as error:
        print(f"  ! {error}")
        return
    show_table(results, f"Results for '{keyword}'")


def filter_and_sort(manager):
    print("\nLeave any filter blank to include everything.")
    status = ask_choice("Status", STATUSES, allow_blank=True)
    priority = ask_choice("Priority", PRIORITIES, allow_blank=True)
    overdue = confirm("Only show overdue tasks?")
    sort_by = ask_choice("Sort by", ["due_date", "priority", "status", "id"])
    results = manager.filter_tasks(status, priority, overdue)
    show_table(manager.sort_tasks(results, sort_by), "Filtered tasks")


def show_summary(manager):
    stats = manager.summary()
    print("\n--- Progress summary ---")
    print(f"Total tasks: {stats['total']}")
    for status, count in stats["by_status"].items():
        print(f"  {status:<12} {count}")
    print(f"Overdue:     {stats['overdue']}")
    # A simple text progress bar, 20 characters wide.
    filled = stats["percent_complete"] // 5
    print(f"Complete:    [{'#' * filled}{'.' * (20 - filled)}] "
          f"{stats['percent_complete']}%")


def clear_completed(manager):
    if confirm("Delete ALL completed tasks?"):
        print(f"Done: {manager.clear_completed()} completed task(s) removed.")


ACTIONS = {
    "1": add_task, "2": view_all, "3": view_details, "4": update_task,
    "5": advance_status, "6": change_status, "7": delete_task,
    "8": search_tasks, "9": filter_and_sort, "10": show_summary,
    "11": clear_completed,
}


def main():
    try:
        manager = TaskManager(DATA_FILE)
    except StorageError as error:
        print(f"Error: {error}")
        sys.exit(1)

    if manager.load_warning:
        print(f"Warning: {manager.load_warning}")
    print(f"Loaded {len(manager.tasks)} task(s).")

    while True:
        print(MENU)
        choice = ask("Choose an option: ")
        if choice == "0":
            print("Tasks saved. Goodbye!")
            break
        action = ACTIONS.get(choice)
        if action is None:
            print("  ! Please enter a number from the menu.")
            continue
        try:
            action(manager)
        except StorageError as error:
            # Disk problems are reported but the program keeps running,
            # so the user can try again or free up space.
            print(f"  ! {error}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or Ctrl+D. Every change is saved as it happens,
        # so nothing is lost by leaving this way.
        print("\nExiting. Your tasks were already saved.")
