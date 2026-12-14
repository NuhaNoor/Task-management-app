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


if __name__ == "__main__":
    unittest.main()
