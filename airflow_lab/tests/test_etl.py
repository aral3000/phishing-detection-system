"""Tes fungsi ETL dan alur satu hari, dari CSV sampai database. Tidak butuh Airflow."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LAB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_DIR))

import etl


def row(url, label):
    return {"url": url, "label": label}


def sample(ds):
    return etl.SAMPLE_DIR / f"urls_{ds}.csv"


class CleanTest(unittest.TestCase):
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

    def test_drops_labels_other_than_0_and_1(self):
        rows = [row("https://a.example", label) for label in ("2", "yes", "-1", "1")]
        self.assertEqual(etl.clean(rows), [row("https://a.example", "1")])

    def test_drops_a_url_that_cannot_be_parsed(self):
        rows = [row("http://[abc", "1"), row("https://a.example", "0")]
        self.assertEqual(etl.clean(rows), [row("https://a.example", "0")])


class LoadTest(unittest.TestCase):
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
        # Pakai data contoh supaya nilai antar kolomnya berbeda. Kalau dua kolom
        # tertukar, tes ini gagal.
        rows = etl.add_features(etl.clean(etl.read_rows(sample("2026-12-22"))))
        etl.load(rows, "2026-12-22", self.db)
        for column in ["url", *etl.FEATURE_COLUMNS]:
            saved = etl.query(self.db, f"SELECT {column} FROM url_features ORDER BY rowid")
            self.assertEqual([value for (value,) in saved], [r[column] for r in rows], column)
        labels = etl.query(self.db, "SELECT label FROM url_features ORDER BY rowid")
        self.assertEqual([value for (value,) in labels], [int(r["label"]) for r in rows])

    def test_an_empty_day_keeps_the_old_data(self):
        etl.load(self.rows, "2026-12-20", self.db)
        with self.assertRaises(ValueError):
            etl.load([], "2026-12-20", self.db)
        self.assertEqual(etl.count_loaded("2026-12-20", self.db), 2)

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
    def test_accepts_matching_counts(self):
        etl.check_counts(expected=10, loaded=10)

    def test_rejects_missing_rows(self):
        with self.assertRaises(ValueError):
            etl.check_counts(expected=10, loaded=9)

    def test_rejects_extra_rows(self):
        with self.assertRaises(ValueError):
            etl.check_counts(expected=10, loaded=11)

    def test_rejects_an_empty_day(self):
        with self.assertRaises(ValueError):
            etl.check_counts(expected=0, loaded=0)


class CheckDroppedTest(unittest.TestCase):
    def test_accepts_a_few_dropped_rows(self):
        etl.check_dropped(total=12, kept=10)
        etl.check_dropped(total=10, kept=5)

    def test_rejects_when_most_rows_are_dropped(self):
        with self.assertRaises(ValueError):
            etl.check_dropped(total=100, kept=1)

    def test_rejects_an_empty_file(self):
        with self.assertRaises(ValueError):
            etl.check_dropped(total=0, kept=0)


class FileAndFeatureTest(unittest.TestCase):
    def test_rows_survive_a_round_trip_to_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "rows.csv"
            rows = [row("https://a.example/x,y", "0"), row("https://b.example", "")]
            etl.write_rows(path, rows)
            self.assertEqual(etl.read_rows(path), rows)

    def test_reads_a_csv_saved_by_excel(self):
        # Excel menambahkan tanda BOM di awal file.
        self.assertEqual(self.read("\ufeffurl,label\nhttps://a.example,1\n"),
                         [row("https://a.example", "1")])

    def test_rejects_a_row_with_the_wrong_number_of_columns(self):
        for line in ("https://a.example/x,y,1", "https://a.example"):
            with self.subTest(line), self.assertRaisesRegex(ValueError, "baris 3"):
                self.read(f"url,label\nhttps://b.example,0\n{line}\n")

    def test_rejects_a_file_without_the_right_columns(self):
        for text in ("", "url;label\nhttps://a.example;1\n", "url\nhttps://a.example\n"):
            with self.subTest(text), self.assertRaisesRegex(ValueError, "kolom"):
                self.read(text)

    def read(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.csv"
            path.write_text(text, encoding="utf-8")
            return etl.read_rows(path)

    def test_adds_all_nine_features(self):
        [result] = etl.add_features([row("http://192.0.2.1/a/b", "1")])
        self.assertEqual(set(result), {"url", "label", *etl.FEATURE_COLUMNS})
        self.assertEqual((result["IpAddress"], result["PathLevel"]), (1, 2))


class OneDayTest(unittest.TestCase):
    """Alur lengkap satu hari, dengan folder dan database sementara."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.db = self.tmp / "lab.db"
        patch = mock.patch.multiple(etl, OUTPUT_DIR=self.tmp / "output", DB_PATH=self.db)
        patch.start()
        self.addCleanup(patch.stop)

    def run_day(self, ds):
        features_path = etl.transform_day(etl.extract_day(ds), ds)
        etl.load_day(features_path, ds)
        etl.check_day(features_path, ds)
        return features_path

    def use_own_file(self, ds, text):
        (self.tmp / f"urls_{ds}.csv").write_text(text, encoding="utf-8")
        patch = mock.patch.object(etl, "SAMPLE_DIR", self.tmp)
        patch.start()
        self.addCleanup(patch.stop)

    def test_each_day_saves_its_own_clean_rows(self):
        for ds, expected in (("2026-12-20", 10), ("2026-12-21", 8), ("2026-12-22", 11)):
            self.run_day(ds)
            saved = etl.query(self.db, "SELECT url FROM url_features WHERE ds = ?", (ds,))
            source = [r["url"] for r in etl.read_rows(sample(ds)) if r["url"] and r["label"]]
            self.assertEqual([url for (url,) in saved], source)
            self.assertEqual(len(saved), expected)

    def test_check_day_notices_a_missing_row(self):
        features_path = self.run_day("2026-12-20")
        etl.query(self.db, "DELETE FROM url_features WHERE rowid = 1")
        with self.assertRaises(ValueError):
            etl.check_day(features_path, "2026-12-20")

    def test_a_broken_file_keeps_the_old_data(self):
        self.run_day("2026-12-20")
        header, good, no_label = "url,label\n", "https://a.example,1\n", "https://a.example,\n"
        for text in ("", header, header + no_label, header + good + no_label * 3):
            with self.subTest(text):
                self.use_own_file("2026-12-20", text)
                with self.assertRaises(ValueError):
                    self.run_day("2026-12-20")
                self.assertEqual(etl.count_loaded("2026-12-20", self.db), 10)

    def test_a_missing_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            etl.extract_day("2026-12-25")

    def test_a_run_without_a_date_explains_what_to_do(self):
        with self.assertRaisesRegex(ValueError, "Clear"):
            etl.extract_day(None)


if __name__ == "__main__":
    unittest.main()
