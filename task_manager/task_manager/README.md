# Task Management System

A command-line task manager written in Python. You can add tasks, track them from To Do through to Completed, and find what matters using search, filters and sorting. Your tasks are saved to a file, so they are still there the next time you open the program.

## The problem it solves

Most people keep track of tasks in their head, on sticky notes or across several apps. Things get missed that way. A deadline slips past because nobody was looking at it.

This program keeps everything in one list. Each task has a priority, a status and an optional due date. The program flags anything overdue, so late work is easy to spot. A student juggling three module deadlines can sort by due date and see straight away what needs doing first.

## What you need

You need Python 3.8 or newer. You can check your version by typing this in a terminal:

```
python --version
```

No extra libraries are needed. The program only uses modules that come with Python (`json`, `os`, `shutil`, `datetime`, `sys` and `unittest`). This was a deliberate choice. It means anyone can run the program without installing anything first.

## How to run it

Open a terminal in the project folder and type:

```
python main.py
```

On some Mac and Linux machines you may need `python3` instead of `python`.

You'll see a numbered menu. Type a number and press Enter.

| Option | What it does |
|---|---|
| 1 | Add a task with a title, description, priority and due date |
| 2 | List all tasks in a table |
| 3 | Show every detail of one task |
| 4 | Edit a task. Press Enter on a field to keep its current value |
| 5 | Move a task to its next status (To Do, then In Progress, then Completed) |
| 6 | Set any status directly, for example to reopen a finished task |
| 7 | Delete a task, after you confirm |
| 8 | Search titles and descriptions for a word |
| 9 | Filter by status, priority or overdue, then sort the results |
| 10 | See a progress summary with a completion bar |
| 11 | Delete all completed tasks in one go |
| 0 | Exit |

Dates are typed the British way, as DD/MM/YYYY. For example, 25/12/2026.

## Where tasks are stored

Tasks are saved to `tasks.json` in the same folder as `main.py`. The file is created the first time you add a task.

The program saves after every change. This matters because it means nothing is lost if the program closes unexpectedly. You don't have to remember to save before exiting.

I chose JSON because it is readable. You can open `tasks.json` in any text editor and see exactly what is stored. It also maps directly onto Python dictionaries, which keeps the saving and loading code short.

## How the code is organised

The code is split into four files. Each one has a single job.

| File | Job |
|---|---|
| `task.py` | The `Task` class and the validation rules, such as "a title cannot be empty" |
| `manager.py` | The `TaskManager` class. It handles adding, finding, updating, deleting, searching, filtering and sorting |
| `storage.py` | Reading and writing the JSON file |
| `main.py` | The menu. It asks questions and prints results |

The reason for this split is that each part can change without breaking the others. For example, if I wanted to switch from JSON to SQLite later, only `storage.py` would need to change. The menu would not notice.

It also makes testing easier. The tests talk to `TaskManager` directly, so they don't need anyone typing into a menu.

## How errors are handled

The aim is that nothing a user types can crash the program.

Every input is checked before it is used. If something is wrong, you get a short message explaining why, and the program asks again. Here are some examples.

* Typing letters where a task ID is expected gives "The ID must be a whole number".
* Typing 31/02/2027 gives "Due date must be a real date", because February has no 31st.
* Choosing a priority that doesn't exist lists the valid options.
* Deleting a task always asks you to confirm first.

The saved file is protected too. If `tasks.json` gets damaged, the program copies it to `tasks.json.bak` and starts a fresh list. Nothing is thrown away. If only one task in the file is damaged, the program skips that task, loads the rest and tells you how many were skipped.

When saving, the program writes to a temporary file first and then swaps it in. So if the computer shuts down mid-save, the old file is still intact.

Pressing Ctrl+C to quit also works safely, because every change has already been saved.

## Running the tests

There are 31 automated tests in the `tests` folder. To run them, type this in the project folder:

```
python -m unittest discover tests -v
```

The tests cover validation, status changes, every CRUD operation, search, filtering, sorting and storage. They include deliberately broken files, to prove the recovery code works. Each test uses its own temporary folder, so your real `tasks.json` is never touched.

## Version control

The project is tracked with Git, which keeps a record of every change. The repository is at: **[add your GitHub link here]**

To see the history of changes, type:

```
git log --oneline
```

The `.gitignore` file stops `tasks.json` and Python's cache files from being uploaded. That way, personal task data stays on your own machine.

## Possible improvements

There are a few things I would add with more time.

* Categories or tags, so tasks could be grouped by module or project.
* Reminders for tasks due in the next day or two.
* Switching storage to SQLite, which would handle thousands of tasks more efficiently than one JSON file.
