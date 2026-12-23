"""DAG latihan: CSV harian -> bersihkan -> fitur URL -> SQLite -> periksa.

File ini hanya mengatur urutan dan jadwal. Isi setiap task ada di etl.py.
"""

import sys
from datetime import timedelta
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
    # Setiap task diulang 2 kali kalau gagal, dengan jeda 10 detik.
    default_args={"retries": 2, "retry_delay": timedelta(seconds=10)},
    tags=["latihan"],
)
def phishing_etl():
    # Airflow mengisi ds dengan tanggal data, misalnya "2026-12-20".
    # Antar task cukup kirim path file. XCom bukan tempat untuk data besar.

    @task
    def extract(ds=None):
        return etl.extract_day(ds)

    @task
    def transform(raw_path, ds=None):
        return etl.transform_day(raw_path, ds)

    @task
    def load(features_path, ds=None):
        etl.load_day(features_path, ds)

    @task
    def quality_check(features_path, ds=None):
        etl.check_day(features_path, ds)

    raw_path = extract()
    features_path = transform(raw_path)
    load(features_path) >> quality_check(features_path)


pipeline = phishing_etl()
