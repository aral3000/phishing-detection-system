"""Tes fungsi ETL. Tidak butuh Airflow. Awalnya merah, hijau setelah TODO 1-3 selesai."""

import sys
import tempfile
import unittest
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_DIR))

import etl


def row(url, label):
    return {"url": url, "label": label}


class CleanTest(unittest.TestCase):
    """TODO 1"""

    def test_drops_rows_without_label(self):
        rows = [row("https://a.example", "0"), row("https://b.example", "")]
        self.assertEqual(etl.clean(rows), [row("https://a.example", "0")])

    def test_drops_rows_without_url(self):
        rows = [row("", "1"), row("https://a.example", "1")]
        self.assertEqual(etl.clean(rows), [row("https://a.example", "1")])

    def test_treats_spaces_as_empty(self):
        rows = [row("https://a.example", "  "), row("   ", "0")]
        self.assertEqual(etl.clean(rows), [])

    def test_keeps_label_zero(self):
        rows = [row("https://a.example", "0")]
        self.assertEqual(etl.clean(rows), rows)


class LoadTest(unittest.TestCase):
    """TODO 2"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "lab.db"
        self.rows = etl.add_features(
            [row("http://192.0.2.1/login", "1"), row("https://a.example", "0")]
        )

    def test_saves_every_row(self):
        etl.load(self.rows, "2026-12-20", self.db)
        self.assertEqual(etl.count_loaded("2026-12-20", self.db), 2)

    def test_saves_values_in_the_right_columns(self):
        etl.load(self.rows, "2026-12-20", self.db)
        saved = etl.query(
            self.db, "SELECT url, label, IpAddress FROM url_features ORDER BY label"
        )
        self.assertEqual(
            saved, [("https://a.example", 0, 0), ("http://192.0.2.1/login", 1, 1)]
        )

    def test_running_the_same_day_twice_does_not_duplicate(self):
        etl.load(self.rows, "2026-12-20", self.db)
        etl.load(self.rows, "2026-12-20", self.db)
        self.assertEqual(etl.count_loaded("2026-12-20", self.db), 2)

    def test_rerunning_one_day_keeps_the_other_days(self):
        etl.load(self.rows, "2026-12-20", self.db)
        etl.load(self.rows, "2026-12-21", self.db)
        etl.load(self.rows[:1], "2026-12-21", self.db)
        self.assertEqual(etl.count_loaded("2026-12-20", self.db), 2)
        self.assertEqual(etl.count_loaded("2026-12-21", self.db), 1)


class CheckCountsTest(unittest.TestCase):
    """TODO 3"""

    def test_accepts_matching_counts(self):
        etl.check_counts(expected=10, loaded=10)

    def test_rejects_missing_rows(self):
        with self.assertRaises(ValueError):
            etl.check_counts(expected=10, loaded=9)

    def test_rejects_an_empty_day(self):
        with self.assertRaises(ValueError):
            etl.check_counts(expected=0, loaded=0)


class ProvidedCodeTest(unittest.TestCase):
    """Bagian yang sudah jadi. Harus hijau sejak awal."""

    def test_rows_survive_a_round_trip_to_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "rows.csv"
            rows = [row("https://a.example/x,y", "0"), row("https://b.example", "")]
            etl.write_rows(path, rows)
            self.assertEqual(etl.read_rows(path), rows)

    def test_adds_all_nine_features(self):
        [result] = etl.add_features([row("http://192.0.2.1/a/b", "1")])
        self.assertEqual(set(result), {"url", "label", *etl.FEATURE_COLUMNS})
        self.assertEqual((result["IpAddress"], result["PathLevel"]), (1, 2))


if __name__ == "__main__":
    unittest.main()
