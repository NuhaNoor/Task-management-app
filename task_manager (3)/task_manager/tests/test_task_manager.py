"""Automated tests for the Task Management System.

Run from the project folder with:  python -m unittest discover tests -v

Each test uses its own temporary folder, so the real tasks.json is
never touched.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta

# Let the tests import the modules in the folder above.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from manager import TaskManager, TaskNotFoundError  # noqa: E402
from storage import load_tasks  # noqa: E402
from task import (Task, ValidationError, match_choice,  # noqa: E402
                  parse_due_date)

TOMORROW = date.today() + timedelta(days=1)
NEXT_WEEK = date.today() + timedelta(days=7)
YESTERDAY = date.today() - timedelta(days=1)


class ValidationTests(unittest.TestCase):
    """The rules that stop bad data getting in."""

    def test_empty_title_rejected(self):
        with self.assertRaises(ValidationError):
            Task(1, "   ")

    def test_long_title_rejected(self):
        with self.assertRaises(ValidationError):
            Task(1, "x" * 61)

    def test_priority_accepts_number_or_any_case(self):
        self.assertEqual(match_choice("1", ["High", "Low"], "P"), "High")
        self.assertEqual(match_choice("low", ["High", "Low"], "P"), "Low")

    def test_invalid_priority_rejected(self):
        with self.assertRaises(ValidationError):
            Task(1, "Essay", priority="Urgent")

    def test_british_date_parsed(self):
        text = TOMORROW.strftime("%d/%m/%Y")
        self.assertEqual(parse_due_date(text), TOMORROW)

    def test_blank_date_means_no_due_date(self):
        self.assertIsNone(parse_due_date(""))

    def test_impossible_date_rejected(self):
        with self.assertRaises(ValidationError):
            parse_due_date("31/02/2030")

    def test_wrong_format_rejected(self):
        with self.assertRaises(ValidationError):
            parse_due_date("2030-01-15")

    def test_past_date_rejected(self):
        with self.assertRaises(ValidationError):
            parse_due_date(YESTERDAY.strftime("%d/%m/%Y"))


class TaskBehaviourTests(unittest.TestCase):

    def test_status_moves_forward_in_order(self):
        task = Task(1, "Revise")
        task.advance_status()
        self.assertEqual(task.status, "In Progress")
        task.advance_status()
        self.assertEqual(task.status, "Completed")
        self.assertEqual(task.completed, date.today())

    def test_cannot_advance_past_completed(self):
        task = Task(1, "Revise", status="Completed")
        with self.assertRaises(ValidationError):
            task.advance_status()

    def test_reopening_clears_completed_date(self):
        task = Task(1, "Revise")
        task.set_status("Completed")
        task.set_status("To Do")
        self.assertIsNone(task.completed)

    def test_overdue_only_when_not_completed(self):
        task = Task(1, "Revise", due_date=YESTERDAY)
        self.assertTrue(task.is_overdue())
        task.set_status("Completed")
        self.assertFalse(task.is_overdue())

    def test_dictionary_round_trip(self):
        task = Task(5, "Revise", "Chapter 3", "High", "In Progress",
                    TOMORROW)
        copy = Task.from_dict(task.to_dict())
        self.assertEqual(copy.to_dict(), task.to_dict())


class ManagerTestBase(unittest.TestCase):
    """Gives every test a fresh manager in a temporary folder."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "tasks.json")
        self.manager = TaskManager(self.path)

    def tearDown(self):
        shutil.rmtree(self.folder)


class CrudTests(ManagerTestBase):

    def test_add_assigns_increasing_ids(self):
        first = self.manager.add_task("A")
        second = self.manager.add_task("B")
        self.assertEqual((first.task_id, second.task_id), (1, 2))

    def test_new_id_follows_highest_existing_id(self):
        self.manager.add_task("A")
        second = self.manager.add_task("B")
        self.manager.delete_task(second.task_id)
        third = self.manager.add_task("C")
        self.assertEqual(third.task_id, 2)
        self.manager.delete_task(1)
        fourth = self.manager.add_task("D")
        self.assertEqual(fourth.task_id, 3)

    def test_get_missing_task_raises(self):
        with self.assertRaises(TaskNotFoundError):
            self.manager.get_task(99)

    def test_update_changes_fields(self):
        task = self.manager.add_task("Old", priority="Low")
        self.manager.update_task(task.task_id, title="New",
                                 priority="High", due_date=TOMORROW)
        self.assertEqual((task.title, task.priority, task.due_date),
                         ("New", "High", TOMORROW))

    def test_bad_update_leaves_task_untouched(self):
        task = self.manager.add_task("Keep me", priority="Low")
        with self.assertRaises(ValidationError):
            self.manager.update_task(task.task_id, title="Changed",
                                     priority="Urgent")
        self.assertEqual((task.title, task.priority), ("Keep me", "Low"))

    def test_delete_removes_task(self):
        task = self.manager.add_task("Bin me")
        self.manager.delete_task(task.task_id)
        self.assertEqual(self.manager.tasks, [])

    def test_clear_completed(self):
        self.manager.add_task("Keep")
        done = self.manager.add_task("Done")
        self.manager.set_status(done.task_id, "Completed")
        self.assertEqual(self.manager.clear_completed(), 1)
        self.assertEqual(len(self.manager.tasks), 1)


class SearchFilterSortTests(ManagerTestBase):

    def setUp(self):
        super().setUp()
        self.manager.add_task("Write essay", "History module", "High",
                              NEXT_WEEK)
        self.manager.add_task("Buy milk", "", "Low", TOMORROW)
        self.manager.add_task("Read chapter", "essay prep", "Medium")
        self.manager.advance_status(2)

    def test_search_is_case_insensitive_and_checks_description(self):
        ids = [t.task_id for t in self.manager.search("ESSAY")]
        self.assertEqual(ids, [1, 3])

    def test_empty_search_rejected(self):
        with self.assertRaises(ValidationError):
            self.manager.search("  ")

    def test_filter_by_status_and_priority(self):
        result = self.manager.filter_tasks(status="In Progress")
        self.assertEqual([t.task_id for t in result], [2])
        result = self.manager.filter_tasks(priority="High")
        self.assertEqual([t.task_id for t in result], [1])

    def test_sort_by_due_date_puts_undated_last(self):
        ordered = self.manager.sort_tasks(self.manager.tasks, "due_date")
        self.assertEqual([t.task_id for t in ordered], [2, 1, 3])

    def test_sort_by_priority(self):
        ordered = self.manager.sort_tasks(self.manager.tasks, "priority")
        self.assertEqual([t.task_id for t in ordered], [1, 3, 2])

    def test_urgency_puts_overdue_first_and_completed_last(self):
        late = self.manager.add_task("Late one", priority="Low")
        late.due_date = YESTERDAY  # set directly to simulate time passing
        self.manager.set_status(1, "Completed")
        ordered = self.manager.sort_tasks(self.manager.tasks, "urgency")
        ids = [t.task_id for t in ordered]
        self.assertEqual(ids[0], late.task_id)
        self.assertEqual(ids[-1], 1)

    def test_distant_deadline_does_not_beat_high_priority(self):
        far = self.manager.add_task("Far off", priority="Medium",
                                    due_date=date.today()
                                    + timedelta(days=60))
        urgent = self.manager.add_task("Important", priority="High")
        ordered = self.manager.sort_tasks([far, urgent], "urgency")
        self.assertEqual([t.title for t in ordered], ["Important", "Far off"])

    def test_close_deadline_beats_high_priority(self):
        soon = self.manager.add_task("Soon", priority="Low",
                                     due_date=TOMORROW)
        big = self.manager.add_task("Important", priority="High")
        ordered = self.manager.sort_tasks([big, soon], "urgency")
        self.assertEqual([t.title for t in ordered], ["Soon", "Important"])

    def test_due_within_filter(self):
        result = self.manager.filter_tasks(due_within_days=3)
        self.assertEqual([t.task_id for t in result], [2])

    def test_filters_combine(self):
        result = self.manager.filter_tasks(priority="High",
                                           due_within_days=7)
        self.assertEqual([t.task_id for t in result], [1])

    def test_focus_list_groups(self):
        late = self.manager.add_task("Late one")
        late.due_date = YESTERDAY
        self.manager.add_task("Big job", priority="High")
        groups = self.manager.focus_list(7)
        self.assertEqual([t.title for t in groups["overdue"]], ["Late one"])
        self.assertEqual([t.task_id for t in groups["due_soon"]], [2, 1])
        self.assertEqual([t.title for t in groups["high_no_date"]],
                         ["Big job"])

    def test_title_exists_ignores_case(self):
        self.assertTrue(self.manager.title_exists("WRITE ESSAY"))
        self.assertFalse(self.manager.title_exists("Write essay",
                                                   ignore_id=1))

    def test_summary(self):
        self.manager.set_status(1, "Completed")
        stats = self.manager.summary()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["by_status"]["Completed"], 1)
        self.assertEqual(stats["percent_complete"], 33)


class StorageTests(ManagerTestBase):

    def test_tasks_survive_restart(self):
        self.manager.add_task("Persist me", "details", "High", TOMORROW)
        reopened = TaskManager(self.path)
        self.assertEqual(reopened.tasks[0].to_dict(),
                         self.manager.tasks[0].to_dict())

    def test_missing_file_starts_empty(self):
        tasks, warning = load_tasks(os.path.join(self.folder, "none.json"))
        self.assertEqual((tasks, warning), ([], None))

    def test_corrupt_file_is_backed_up_not_crashed(self):
        with open(self.path, "w", encoding="utf-8") as file:
            file.write("{ this is not json")
        manager = TaskManager(self.path)
        self.assertEqual(manager.tasks, [])
        self.assertIn("damaged", manager.load_warning)
        self.assertTrue(os.path.exists(self.path + ".bak"))

    def test_one_bad_record_is_skipped(self):
        good = Task(1, "Fine").to_dict()
        with open(self.path, "w", encoding="utf-8") as file:
            json.dump([good, {"title": "no id"}], file)
        manager = TaskManager(self.path)
        self.assertEqual(len(manager.tasks), 1)
        self.assertIn("1 damaged", manager.load_warning)


class MenuTests(unittest.TestCase):
    """Drive the real menu with typed input, including mistakes.

    These prove the program never crashes on bad input and always
    gives feedback.
    """

    def run_menu(self, *lines):
        """Run main() with the given lines as keyboard input."""
        import io
        from unittest import mock
        import main as menu

        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        typed = iter(lines)
        output = io.StringIO()
        with mock.patch.object(menu, "DATA_FILE",
                               os.path.join(folder, "tasks.json")), \
                mock.patch("builtins.input", lambda _: next(typed)), \
                mock.patch("sys.stdout", output):
            menu.main()
        return output.getvalue()

    def test_advancing_completed_task_does_not_crash(self):
        out = self.run_menu("7", "Essay", "", "1", "",
                            "9", "1", "9", "1", "9", "1", "0")
        self.assertIn("already Completed", out)
        self.assertIn("Goodbye", out)

    def test_bad_update_input_is_asked_again(self):
        out = self.run_menu("7", "Essay", "", "1", "",
                            "8", "1", "x" * 70, "New name", "", "", "",
                            "0")
        self.assertIn("60 characters or fewer", out)
        self.assertIn("title changed", out)

    def test_every_operation_gives_feedback(self):
        out = self.run_menu("3",                      # no tasks yet
                            "7", "Essay", "", "1", "",  # add
                            "10", "1", "2",           # change status
                            "11", "1", "n",           # cancel delete
                            "12",                     # nothing to clear
                            "abc", "0")
        for message in ("no tasks yet", "added", "changed from",
                        "was not deleted", "no completed tasks",
                        "not on the menu"):
            self.assertIn(message, out)

    def test_zero_cancels_filter_at_sort_question(self):
        out = self.run_menu("5", "", "", "", "0", "0")
        self.assertIn("Cancelled. Nothing was changed.", out)
        self.assertIn("Goodbye", out)

    def test_zero_cancels_add_part_way_and_nothing_is_added(self):
        out = self.run_menu("7", "Essay", "", "0", "1", "0")
        self.assertIn("Cancelled. Nothing was changed.", out)
        self.assertIn("no tasks yet", out)

    def test_enter_cancels_add_at_title(self):
        out = self.run_menu("7", "", "0")
        self.assertIn("No task was added", out)


if __name__ == "__main__":
    unittest.main()
