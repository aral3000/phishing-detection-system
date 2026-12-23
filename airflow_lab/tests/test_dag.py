"""Tes susunan DAG. Butuh Airflow, jadi dilewati di Windows. Hijau setelah TODO 4-5 selesai."""

import importlib.util
import sys
import unittest
from datetime import timedelta
from pathlib import Path

DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"


@unittest.skipUnless(importlib.util.find_spec("airflow"), "Airflow belum terpasang")
class DagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(DAGS_DIR))
        import phishing_etl

        cls.dag = phishing_etl.pipeline

    def test_extract_exists(self):
        self.assertIn("extract", self.dag.task_ids)

    def test_tasks_run_in_order(self):
        """TODO 4"""
        order = ["extract", "transform", "load", "quality_check"]
        self.assertEqual(set(self.dag.task_ids), set(order))
        for before, after in zip(order, order[1:]):
            self.assertIn(before, self.dag.get_task(after).upstream_task_ids)

    def test_every_task_retries(self):
        """TODO 5"""
        for task in self.dag.tasks:
            self.assertGreaterEqual(task.retries, 2, task.task_id)
            self.assertLessEqual(task.retry_delay, timedelta(minutes=1), task.task_id)


if __name__ == "__main__":
    unittest.main()
