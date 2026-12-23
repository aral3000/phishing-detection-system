"""Fungsi ETL untuk latihan Airflow.

Semua logika ada di sini, bukan di file DAG, supaya bisa dites tanpa Airflow.
Kerjakan TODO 1 sampai 3, lalu jalankan:

    python -m unittest discover -s tests -v
"""

import csv
import sqlite3
import sys
from contextlib import contextmanager
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB_DIR.parent))

from src.features import FEATURE_COLUMNS, extract_features  # noqa: E402

SAMPLE_DIR = LAB_DIR / "sample_data"
OUTPUT_DIR = LAB_DIR / "output"
DB_PATH = OUTPUT_DIR / "phishing.db"

# Kolom tabel url_features, sesuai urutannya.
TABLE_COLUMNS = ["ds", "url", "label", *FEATURE_COLUMNS]


# --- Bagian Anda -----------------------------------------------------------


def clean(rows):
    """TODO 1: kembalikan hanya baris yang url DAN label-nya terisi.

    Setiap baris berbentuk {"url": "...", "label": "0" / "1" / ""}.
    Teks yang isinya cuma spasi dianggap kosong. Label "0" adalah data sah.
    """
    raise NotImplementedError("TODO 1: clean")


def load(rows, ds, db_path=DB_PATH):
    """TODO 2: simpan rows ke tabel url_features untuk tanggal ds.

    Syaratnya idempotent: dijalankan ulang untuk tanggal yang sama, hasilnya
    tetap sama. Tidak boleh dobel, dan data tanggal lain tidak boleh hilang.

    Petunjuk:
        with connect(db_path) as conn:
            conn.execute("... WHERE ds = ?", (ds,))
            conn.executemany("INSERT INTO ...", daftar_nilai)

    Urutan kolomnya ada di TABLE_COLUMNS. Pakai tanda tanya (?) untuk nilai,
    jangan menempelkan nilai langsung ke teks SQL.
    """
    raise NotImplementedError("TODO 2: load")


def check_counts(expected, loaded):
    """TODO 3: raise ValueError kalau jumlahnya beda, atau kalau expected 0.

    Tulis kedua angkanya di pesan error, karena pesan itu yang nanti Anda baca
    di log Airflow.
    """
    raise NotImplementedError("TODO 3: check_counts")


# --- Sudah jadi, cukup dibaca ----------------------------------------------


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_rows(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader()
        writer.writerows(rows)


def add_features(rows):
    """Tambahkan 9 fitur URL dari src/features.py ke setiap baris."""
    return [{**row, **extract_features(row["url"])} for row in rows]


@contextmanager
def connect(db_path=DB_PATH):
    """Buka database. Perubahan disimpan kalau sukses, dibatalkan kalau error."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        features = ", ".join(f"{name} INTEGER" for name in FEATURE_COLUMNS)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS url_features "
            f"(ds TEXT, url TEXT, label INTEGER, {features})"
        )
        with conn:
            yield conn
    finally:
        conn.close()


def query(db_path, sql, params=()):
    with connect(db_path) as conn:
        return conn.execute(sql, params).fetchall()


def count_loaded(ds, db_path=DB_PATH):
    sql = "SELECT COUNT(*) FROM url_features WHERE ds = ?"
    return query(db_path, sql, (ds,))[0][0]
