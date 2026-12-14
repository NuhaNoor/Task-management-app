"""Saving and loading tasks to a JSON file.

JSON was chosen because it is part of Python's standard library, it is
human-readable, and it maps neatly onto Python dictionaries and lists.
"""

import json
import os
import shutil

from task import Task


class StorageError(Exception):
    """Raised when tasks cannot be read from or written to disk."""


def load_tasks(path):
    """Read tasks from the JSON file at path.

    Returns a tuple of (tasks, warning). The warning is None when all
    went well, or a message for the user if the file had to be
    recovered. A missing file is normal on first run, so it simply
    returns an empty list.
    """
    if not os.path.exists(path):
        return [], None

    try:
        with open(path, "r", encoding="utf-8") as file:
            raw = json.load(file)
        if not isinstance(raw, list):
            raise ValueError("Top level of the file is not a list.")
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        # The whole file is unreadable. Keep a copy so nothing is lost,
        # then start fresh instead of crashing.
        backup = _backup_file(path)
        return [], (f"The task file was damaged. A copy was saved to "
                    f"'{backup}' and a new empty list has been started.")
    except OSError as error:
        raise StorageError(f"Could not open the task file: {error}") from error

    tasks = []
    skipped = 0
    for item in raw:
        try:
            tasks.append(Task.from_dict(item))
        except (KeyError, TypeError, ValueError):
            # One bad record should not stop the others from loading.
            skipped += 1

    warning = None
    if skipped:
        warning = (f"{skipped} damaged task(s) could not be loaded and "
                   "were skipped.")
    return tasks, warning


def save_tasks(path, tasks):
    """Write all tasks to the JSON file.

    It writes to a temporary file first and then swaps it in. If the
    program is closed halfway through saving, the original file is
    still intact.
    """
    temp_path = path + ".tmp"
    data = [task.to_dict() for task in tasks]
    try:
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        os.replace(temp_path, path)
    except OSError as error:
        raise StorageError(f"Could not save tasks: {error}") from error


def _backup_file(path):
    """Copy a damaged file to path.bak (or .bak1, .bak2...)."""
    backup = path + ".bak"
    counter = 1
    while os.path.exists(backup):
        backup = f"{path}.bak{counter}"
        counter += 1
    shutil.copy(path, backup)
    return backup
