"""Fungsi ETL untuk latihan Airflow.

Semua logika ada di sini, bukan di file DAG, supaya bisa dites tanpa Airflow:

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


# --- Aturan pipeline -------------------------------------------------------


def clean(rows):
    """Kembalikan hanya baris yang url-nya bisa dibaca dan label-nya 0 atau 1.

    Setiap baris berbentuk {"url": "...", "label": "0" / "1" / ""}.
    Teks yang isinya cuma spasi dianggap kosong.
    """
    hasil = []
    for row in rows:
        url, label = row["url"].strip(), row["label"].strip()
        if url and label in ("0", "1") and can_parse(url):
            hasil.append(row)
    return hasil


def check_dropped(total, kept):
    """Hentikan run kalau lebih dari separuh baris terbuang saat dibersihkan."""
    if kept == 0 or kept < total / 2:
        raise ValueError(f"Hanya {kept} dari {total} baris yang bisa dipakai")


def load(rows, ds, db_path=DB_PATH):
    """Ganti isi tabel untuk tanggal ds dengan rows.

    Idempotent: data lama tanggal itu dihapus dulu, jadi run ulang tidak dobel.
    Hapus dan simpan ada di satu transaksi, jadi kalau gagal data lama kembali.
    """
    if not rows:
        raise ValueError(f"Tidak ada baris untuk {ds}, data lama tidak diubah")

    daftar = []
    for row in rows:
        nilai = [ds]
        for kolom in TABLE_COLUMNS[1:]:
            nilai.append(row[kolom])
        daftar.append(nilai)

    with connect(db_path) as conn:
        conn.execute("DELETE FROM url_features WHERE ds = ?", (ds,))
        conn.executemany(
            "INSERT INTO url_features VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            daftar,
        )


def check_counts(expected, loaded):
    """Pastikan jumlah baris di database sama dengan hasil transform."""
    if expected == 0:
        raise ValueError(f"Tidak ada data: expected {expected}, loaded {loaded}")
    if expected != loaded:
        raise ValueError(f"Jumlah beda: expected {expected}, loaded {loaded}")


# --- Isi setiap task di DAG ------------------------------------------------


def extract_day(ds):
    """Salin CSV tanggal ds ke folder output, lalu kembalikan path-nya."""
    if not ds:
        raise ValueError(
            "Run ini tidak punya tanggal data. Untuk mengulang satu tanggal, "
            "pakai Clear pada run yang sudah ada, bukan Trigger."
        )
    rows = read_rows(SAMPLE_DIR / f"urls_{ds}.csv")
    print(f"{ds}: {len(rows)} baris mentah")
    path = OUTPUT_DIR / ds / "raw.csv"
    write_rows(path, rows)
    return str(path)


def transform_day(raw_path, ds):
    """Bersihkan data mentah, tambahkan fitur, lalu kembalikan path hasilnya."""
    raw = read_rows(raw_path)
    rows = add_features(clean(raw))
    print(f"{ds}: {len(rows)} dari {len(raw)} baris lolos pembersihan")
    check_dropped(len(raw), len(rows))
    path = OUTPUT_DIR / ds / "features.csv"
    write_rows(path, rows)
    return str(path)


def load_day(features_path, ds):
    load(read_rows(features_path), ds, DB_PATH)


def check_day(features_path, ds):
    expected = len(read_rows(features_path))
    loaded = count_loaded(ds, DB_PATH)
    print(f"{ds}: harapan {expected} baris, di database {loaded} baris")
    check_counts(expected, loaded)


# --- Fungsi bantu ----------------------------------------------------------


def read_rows(path):
    # utf-8-sig juga bisa membaca CSV dari Excel, yang diawali tanda BOM.
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not {"url", "label"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: kolom url dan label tidak ditemukan")
        rows = []
        for row in reader:
            # DictReader memakai None kalau kolomnya kelebihan atau kurang.
            if None in row or None in row.values():
                raise ValueError(
                    f"{path}, baris {reader.line_num}: jumlah kolom salah. "
                    "URL yang berisi koma harus diapit tanda kutip."
                )
            rows.append(row)
        return rows


def write_rows(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]) if rows else ["url", "label"])
        writer.writeheader()
        writer.writerows(rows)


def can_parse(url):
    """False untuk URL rusak seperti http://[abc, supaya tidak menggagalkan sehari penuh."""
    try:
        extract_features(url)
    except ValueError:
        return False
    return True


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
