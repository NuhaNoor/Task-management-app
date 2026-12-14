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

# How many days ahead counts as "due soon".
DUE_SOON_DAYS = 7

MENU = """
============ TASK MANAGER ============
 VIEW AND ORGANISE
  1. View all tasks (most urgent first)
  2. Focus list (overdue and due soon)
  3. View task details
  4. Search tasks
  5. Filter and sort tasks
  6. Progress summary
 MANAGE
  7. Add a task
  8. Update a task
  9. Move task to next status
 10. Change task status
 11. Delete a task
 12. Clear completed tasks

  0. Exit
======================================"""


# ---------- Input helpers ----------
# Each helper keeps asking until it gets a valid answer, so a typing
# mistake never crashes the program or sends the user back to the menu.

# A unique marker meaning "the user left this field unchanged". None
# cannot be used for this, because None is a real value (no due date).
KEEP = object()


class CancelAction(Exception):
    """Raised when the user types 0 to leave a question.

    Using an exception means one line in the menu loop handles cancel
    for every action. Nothing is saved until the end of an action, so
    cancelling part way through never leaves a half-made change.
    """


def ask(prompt):
    """input() with surrounding spaces removed."""
    return input(prompt).strip()


def ask_valid(prompt, check):
    """Ask repeatedly until check(answer) succeeds, then return the result."""
    while True:
        try:
            return check(ask(prompt))
        except ValidationError as error:
            print(f"  ! {error} Please try again.")


def ask_optional(prompt, check, blank_means="keep the current value"):
    """Like ask_valid, but a blank answer returns KEEP."""
    while True:
        answer = ask(prompt)
        if not answer:
            return KEEP
        try:
            return check(answer)
        except ValidationError as error:
            print(f"  ! {error} Please try again, or press Enter to "
                  f"{blank_means}.")


def ask_task_id(manager):
    """Ask for a task ID and return the matching task, or None to cancel."""
    if not manager.tasks:
        print("You have no tasks yet. Choose option 7 to add one.")
        return None
    while True:
        answer = ask("Enter task ID (0 or Enter to cancel): ")
        if not answer or answer == "0":
            print("Cancelled. Returning to the menu.")
            return None
        if not answer.isdigit():
            print("  ! The ID must be a whole number, for example 3. "
                  "Use option 1 to see all IDs.")
            continue
        try:
            return manager.get_task(int(answer))
        except TaskNotFoundError as error:
            print(f"  ! {error} Use option 1 to see all IDs.")


def ask_choice(label, options, allow_blank=False, blank_hint="skip"):
    """Show numbered options and return the one chosen.

    Typing 0 always cancels the whole action and returns to the menu,
    so the user can never get stuck in a question. If allow_blank is
    set, pressing Enter returns None (used for "skip" or "keep it").
    """
    numbered = "  ".join(f"{i}) {opt}" for i, opt in enumerate(options, 1))
    prompt = f"{label}: {numbered}  0) Cancel"
    if allow_blank:
        prompt += f"  (Enter to {blank_hint})"

    while True:
        answer = ask(prompt + "\n> ")
        if answer == "0":
            raise CancelAction()
        if not answer and allow_blank:
            return None
        try:
            return match_choice(answer, options, label)
        except ValidationError as error:
            print(f"  ! {error} Type the number or the word, or 0 to "
                  "cancel.")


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

def show_table(tasks, heading="Tasks", empty_message="No tasks to show."):
    """Print tasks as a simple aligned table."""
    print(f"\n--- {heading} ({len(tasks)}) ---")
    if not tasks:
        print(empty_message)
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


# ---------- View and organise ----------

def view_all(manager):
    show_table(manager.sort_tasks(manager.tasks, "urgency"),
               "All tasks, most urgent first",
               "You have no tasks yet. Choose option 7 to add one.")


def focus_list(manager):
    """Show only what needs attention, grouped by how urgent it is."""
    groups = manager.focus_list(DUE_SOON_DAYS)
    show_table(groups["overdue"], "Overdue", "Nothing overdue.")
    show_table(groups["due_soon"], f"Due in the next {DUE_SOON_DAYS} days",
               "Nothing due this week.")
    show_table(groups["high_no_date"], "High priority with no due date",
               "None.")


def view_details(manager):
    task = ask_task_id(manager)
    if task:
        show_details(task)


def search_tasks(manager):
    keyword = ask("Search title and description for (Enter to cancel): ")
    if not keyword:
        print("Cancelled. Returning to the menu.")
        return
    show_table(manager.sort_tasks(manager.search(keyword), "urgency"),
               f"Results for '{keyword}'",
               f"No tasks contain '{keyword}'. Try a shorter word.")


def filter_and_sort(manager):
    print("\nChoose filters. Press Enter to skip any of them.")
    status = ask_choice("Status", STATUSES, allow_blank=True)
    priority = ask_choice("Priority", PRIORITIES, allow_blank=True)
    timing = ask_choice("Due", ["Overdue only", f"Next {DUE_SOON_DAYS} days"],
                        allow_blank=True)
    sort_by = ask_choice("Sort by",
                         ["urgency", "due_date", "priority", "status", "id"])
    overdue_only = timing == "Overdue only"
    due_soon = DUE_SOON_DAYS if timing and not overdue_only else None
    results = manager.filter_tasks(status, priority, overdue_only, due_soon)
    # Tell the user exactly which filters were applied.
    applied = [f for f in (status, priority, timing) if f] or ["none"]
    show_table(manager.sort_tasks(results, sort_by),
               f"Filters: {', '.join(applied)} | sorted by {sort_by}",
               "No tasks match those filters.")


def show_summary(manager):
    stats = manager.summary()
    print("\n--- Progress summary ---")
    if stats["total"] == 0:
        print("You have no tasks yet. Choose option 7 to add one.")
        return
    print(f"Total tasks: {stats['total']}")
    for status, count in stats["by_status"].items():
        print(f"  {status:<12} {count}")
    print(f"Overdue:     {stats['overdue']}")
    # A simple text progress bar, 20 characters wide.
    filled = stats["percent_complete"] // 5
    print(f"Complete:    [{'#' * filled}{'.' * (20 - filled)}] "
          f"{stats['percent_complete']}%")


# ---------- Manage ----------

def add_task(manager):
    print("\n--- Add a task ---")
    title = ask_optional(
        f"Title (max {MAX_TITLE_LENGTH} characters, Enter to cancel): ",
        validate_title, blank_means="cancel")
    if title is KEEP:
        print("Cancelled. No task was added.")
        return
    if manager.title_exists(title) and not confirm(
            f"A task called '{title}' already exists. Add another?"):
        print("Cancelled. No task was added.")
        return
    description = ask_valid(
        f"Description (optional, max {MAX_DESCRIPTION_LENGTH}): ",
        validate_description)
    priority = ask_choice("Priority", PRIORITIES)
    due = ask_valid("Due date DD/MM/YYYY (optional, Enter to skip): ",
                    parse_due_date)
    task = manager.add_task(title, description, priority, due)
    print(f"\nDone: Task {task.task_id} '{task.title}' added "
          f"({task.priority} priority, due {task.due_date_display()}).")


def update_task(manager):
    task = ask_task_id(manager)
    if not task:
        return
    show_details(task)
    print("\nPress Enter on any field to keep its current value.")

    # Every answer is validated as it is typed, so a mistake is caught
    # straight away and the user can fix just that field.
    answers = {
        "title": ask_optional("New title: ", validate_title),
        "description": ask_optional(
            "New description (type - to clear it): ",
            lambda text: "" if text == "-" else validate_description(text)),
        "priority": ask_choice("New priority", PRIORITIES, allow_blank=True,
                               blank_hint="keep it")
        or KEEP,
        "due_date": ask_optional(
            "New due date DD/MM/YYYY (type - to remove it): ",
            lambda text: None if text == "-" else parse_due_date(text)),
    }
    changes = {field: value for field, value in answers.items()
               if value is not KEEP}

    if not changes:
        print("No changes made.")
        return
    manager.update_task(task.task_id, **changes)
    print(f"\nDone: Task {task.task_id} updated "
          f"({', '.join(f.replace('_', ' ') for f in changes)} changed).")


def advance_status(manager):
    task = ask_task_id(manager)
    if not task:
        return
    if task.status == "Completed":
        # Explain what to do instead of just refusing.
        print(f"Task {task.task_id} is already Completed. "
              "Use option 10 if you want to reopen it.")
        return
    old = task.status
    manager.advance_status(task.task_id)
    print(f"Done: Task {task.task_id} moved from {old} to {task.status}.")


def change_status(manager):
    task = ask_task_id(manager)
    if not task:
        return
    print(f"Current status: {task.status}")
    new = ask_choice("New status", STATUSES)
    if new == task.status:
        print(f"Task {task.task_id} is already {new}. Nothing changed.")
        return
    old = task.status
    manager.set_status(task.task_id, new)
    print(f"Done: Task {task.task_id} changed from {old} to {new}.")


def delete_task(manager):
    task = ask_task_id(manager)
    if not task:
        return
    if confirm(f"Delete task {task.task_id} '{task.title}'? "
               "This cannot be undone."):
        manager.delete_task(task.task_id)
        print(f"Done: Task {task.task_id} '{task.title}' deleted.")
    else:
        print("Cancelled. The task was not deleted.")


def clear_completed(manager):
    count = manager.summary()["by_status"]["Completed"]
    if count == 0:
        print("There are no completed tasks to clear.")
        return
    if confirm(f"Delete all {count} completed task(s)? This cannot be "
               "undone."):
        print(f"Done: {manager.clear_completed()} completed task(s) "
              "removed.")
    else:
        print("Cancelled. Nothing was deleted.")


ACTIONS = {
    "1": view_all, "2": focus_list, "3": view_details, "4": search_tasks,
    "5": filter_and_sort, "6": show_summary, "7": add_task,
    "8": update_task, "9": advance_status, "10": change_status,
    "11": delete_task, "12": clear_completed,
}


def main():
    try:
        manager = TaskManager(DATA_FILE)
    except StorageError as error:
        print(f"Error: {error}")
        print("Check the file is not open in another program, then try "
              "again.")
        sys.exit(1)

    if manager.load_warning:
        print(f"Warning: {manager.load_warning}")
    print(f"Loaded {len(manager.tasks)} task(s) from {DATA_FILE}.")

    while True:
        print(MENU)
        choice = ask("Choose an option (0-12): ")
        if choice == "0":
            print("All changes are saved. Goodbye!")
            break
        action = ACTIONS.get(choice)
        if action is None:
            print(f"  ! '{choice}' is not on the menu. Please type a "
                  "number from 0 to 12.")
            continue
        try:
            action(manager)
        except CancelAction:
            print("Cancelled. Nothing was changed.")
        except StorageError as error:
            # Disk problems are reported but the program keeps running.
            # The change stays in memory and is written at the next
            # successful save.
            print(f"  ! {error}")
            print("  Your change is kept while the program is open. "
                  "It will be saved the next time saving works.")
        except (ValidationError, TaskNotFoundError) as error:
            # The menu functions check input first, so this is a safety
            # net in case a rule is missed.
            print(f"  ! {error}")
        except Exception as error:  # pylint: disable=broad-except
            # Last line of defence. Catching everything is normally
            # avoided, but at the top of a menu loop it means one
            # unexpected bug ends one action, not the whole program.
            print(f"  ! Something unexpected went wrong: {error}")
            print("  Your saved tasks are safe. Please try again.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or Ctrl+D. Every change is saved as it happens,
        # so nothing is lost by leaving this way.
        print("\nExiting. Your tasks were already saved.")
