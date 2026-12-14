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

You'll see a numbered menu split into two groups. The first group helps you see and organise your work. The second group changes it. Type a number and press Enter.

| Option | What it does |
|---|---|
| 1 | List all tasks, most urgent first |
| 2 | Focus list: what is overdue, what is due in the next 7 days, and high-priority tasks with no date |
| 3 | Show every detail of one task |
| 4 | Search titles and descriptions for a word |
| 5 | Filter by status, priority and timing, then choose how to sort |
| 6 | See a progress summary with a completion bar |
| 7 | Add a task with a title, description, priority and due date |
| 8 | Edit a task. Press Enter on a field to keep its current value |
| 9 | Move a task to its next status (To Do, then In Progress, then Completed) |
| 10 | Set any status directly, for example to reopen a finished task |
| 11 | Delete a task, after you confirm |
| 12 | Delete all completed tasks in one go, after you confirm |
| 0 | Exit |

Dates are typed the British way, as DD/MM/YYYY. For example, 25/12/2026.

You can always back out. Every multiple-choice question has a **0) Cancel** option, and typing 0 takes you straight back to the menu. When asked for a task ID or a new task's title, pressing Enter also cancels. Nothing is saved until an action is finished, so cancelling half way through never leaves a half-made change.

## How it helps you organise

A long list of tasks doesn't tell you what to do next. So the program does some of that thinking for you.

The main list is sorted by urgency, not by the order tasks were added. The rule is simple: deadlines this week come first, then importance.

In practice, overdue tasks go at the top. Next come tasks due in the next 7 days, nearest first. Everything else is sorted by priority, so High comes before Medium and Medium before Low. Finished tasks sink to the bottom, so they stay out of the way without disappearing.

I chose this rule after testing an earlier version. That version put any task with a due date above any task without one. So a Medium task due in six months appeared above a High task with no date, which made the priority field almost pointless. Now a deadline only outranks priority when it is close.

The focus list (option 2) goes a step further. It only shows unfinished work and splits it into three groups. You see what is already late, what is due this week, and what is important but has no deadline. That last group matters because a big piece of work with no date, like planning a dissertation, is easy to keep putting off.

Filters can be combined. For example, you can ask for High priority tasks due in the next 7 days. The results heading repeats the filters you chose, so you always know what you're looking at.

When you add a task with the same name as an existing one, the program asks before adding it. This stops accidental duplicates cluttering the list.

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

Every input is checked as soon as it is typed. If something is wrong, you get a short message explaining why, and the program asks for just that answer again. You don't lose what you've already typed. Here are some examples.

* Typing letters where a task ID is expected gives "The ID must be a whole number", and points you to option 1 to see the IDs.
* Typing 31/02/2027 gives "Due date must be a real date", because February has no 31st.
* Choosing a priority that doesn't exist lists the valid options. You can type the number or the word.
* Trying to move a completed task forward explains that it is already completed and how to reopen it.
* Choosing a task option when the list is empty tells you to add a task first.

Every action ends with a message saying what happened. Adding a task repeats its details back to you. Updating a task lists which fields changed. Deleting always asks you to confirm first and says the action cannot be undone. Cancelling says that nothing was changed.

The menu loop also has a safety net. If an unexpected error ever gets through, the program reports it and returns to the menu instead of closing. Your saved tasks are not affected.

The saved file is protected too. If `tasks.json` gets damaged, the program copies it to `tasks.json.bak` and starts a fresh list. Nothing is thrown away. If only one task in the file is damaged, the program skips that task, loads the rest and tells you how many were skipped.

When saving, the program writes to a temporary file first and then swaps it in. So if the computer shuts down mid-save, the old file is still intact.

Pressing Ctrl+C to quit also works safely, because every change has already been saved.

## Running the tests

There are 44 automated tests in the `tests` folder. To run them, type this in the project folder:

```
python -m unittest discover tests -v
```

The tests cover validation, status changes, every CRUD operation, search, filtering, sorting and storage. They include deliberately broken files, to prove the recovery code works. A few tests also type into the real menu, including wrong answers, to prove it never crashes, always gives feedback and can always be cancelled. Each test uses its own temporary folder, so your real `tasks.json` is never touched.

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
