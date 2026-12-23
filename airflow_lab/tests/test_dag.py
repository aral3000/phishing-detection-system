"""Tes DAG: susunan, pengaturan, dan isi setiap task. Butuh Airflow, jadi dilewati di Windows."""

import importlib.util
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"


@unittest.skipUnless(importlib.util.find_spec("airflow"), "Airflow belum terpasang")
class DagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(DAGS_DIR))
        import phishing_etl

        cls.dag = phishing_etl.pipeline
        cls.etl = phishing_etl.etl

    def test_tasks_run_in_order(self):
        upstream = {task.task_id: task.upstream_task_ids for task in self.dag.tasks}
        self.assertEqual(
            upstream,
            {
                "extract": set(),
                "transform": {"extract"},
                "load": {"transform"},
                "quality_check": {"transform", "load"},
            },
        )

    def test_every_task_retries_twice_after_ten_seconds(self):
        for task in self.dag.tasks:
            self.assertEqual(task.retries, 2, task.task_id)
            self.assertEqual(task.retry_delay, timedelta(seconds=10), task.task_id)

    def test_old_days_are_not_filled_automatically(self):
        self.assertFalse(self.dag.catchup)
        self.assertEqual(self.dag.max_active_runs, 1)

    def test_tasks_do_their_work(self):
        def call(task_id, *args):
            return self.dag.get_task(task_id).python_callable(*args, ds="2026-12-21")

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "lab.db"
            with mock.patch.multiple(self.etl, OUTPUT_DIR=Path(tmp), DB_PATH=db):
                features_path = call("transform", call("extract"))
                call("load", features_path)
                call("quality_check", features_path)
                self.assertEqual(self.etl.count_loaded("2026-12-21", db), 8)

                self.etl.query(db, "DELETE FROM url_features WHERE rowid = 1")
                with self.assertRaises(ValueError):
                    call("quality_check", features_path)


if __name__ == "__main__":
    unittest.main()
