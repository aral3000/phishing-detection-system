"""DAG latihan: CSV harian -> bersihkan -> fitur URL -> SQLite -> periksa.

Kerjakan TODO 4 dan 5 setelah tes TODO 1-3 di etl.py hijau.
"""

import sys
from datetime import timedelta  # noqa: F401  (dipakai di TODO 5)
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etl  # noqa: E402


@dag(
    dag_id="phishing_etl",
    schedule="@daily",
    # Sampel datanya cuma ada untuk 20, 21, dan 22 Desember 2026.
    start_date=pendulum.datetime(2026, 12, 20, tz="UTC"),
    end_date=pendulum.datetime(2026, 12, 22, tz="UTC"),
    catchup=False,
    # SQLite cuma sanggup satu penulis. Backfill tidak ikut batas ini, jadi pakai
    # --max-active-runs 1 di perintahnya.
    max_active_runs=1,
    # TODO 5: setiap task diulang 2 kali kalau gagal, dengan jeda 10 detik.
    default_args={"retries": 2, "retry_delay": timedelta(seconds=10)},
    tags=["latihan"],
)
def phishing_etl():
    # Airflow mengisi ds dengan tanggal data, misalnya "2026-12-20".
    # Antar task cukup kirim path file. XCom bukan tempat untuk data besar.

    @task
    def extract(ds=None):
        rows = etl.read_rows(etl.SAMPLE_DIR / f"urls_{ds}.csv")
        print(f"{ds}: {len(rows)} baris mentah")
        path = etl.OUTPUT_DIR / ds / "raw.csv"
        etl.write_rows(path, rows)
        return str(path)

    @task
    def transform(raw_path, ds=None):
        raw = etl.read_rows(raw_path)
        rows = etl.add_features(etl.clean(raw))
        print(f"{ds}: {len(rows)} dari {len(raw)} baris lolos pembersihan")
        path = etl.OUTPUT_DIR / ds / "features.csv"
        etl.write_rows(path, rows)
        return str(path)

    @task
    def load(features_path, ds=None):
        etl.load(etl.read_rows(features_path), ds)

    @task
    def quality_check(features_path, ds=None):
        expected = len(etl.read_rows(features_path))
        loaded = etl.count_loaded(ds)
        print(f"{ds}: harapan {expected} baris, di database {loaded} baris")
        etl.check_counts(expected, loaded)

    raw_path = extract()
    features_path = transform(raw_path)
    load(features_path) >> quality_check(features_path)


pipeline = phishing_etl()
