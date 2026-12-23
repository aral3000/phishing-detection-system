# Latihan Airflow: pipeline URL phishing

Pipeline harian yang membaca CSV URL, membuang baris tidak lengkap, membuat 9 fitur
dari `src/features.py`, menyimpannya ke SQLite, lalu memeriksa jumlah barisnya.

```text
extract -> transform -> load -> quality_check
```

Data di `sample_data/` adalah data buatan (domain `.example` dan IP dokumentasi),
bukan dataset asli. Label: `1` = phishing, `0` = sah.

## 1. Siapkan Codespace

Di GitHub, buka repo ini, pilih branch `airflow-lab`, lalu
**Code > Codespaces > Create codespace on airflow-lab**.

Di terminal Codespace:

```bash
bash airflow_lab/setup.sh
```

```bash
cd airflow_lab
```

```bash
source activate.sh
```

`source activate.sh` perlu diulang setiap kali membuka terminal baru.

## 2. Isi fungsi ETL (TODO 1 sampai 3)

Buka `etl.py`, kerjakan satu TODO, lalu jalankan tes:

```bash
python -m unittest discover -s tests -v
```

Tes di `test_etl.py` harus hijau semua sebelum lanjut.

## 3. Susun DAG (TODO 4 dan 5)

Buka `dags/phishing_etl.py`, kerjakan TODO 4 dan 5, lalu jalankan tes yang sama.
Setelah semuanya hijau, coba satu tanggal tanpa scheduler:

```bash
airflow dags test phishing_etl 2026-12-20
```

Lihat hasilnya:

```bash
python -c "import etl; print(etl.query(etl.DB_PATH, 'SELECT ds, COUNT(*), SUM(label) FROM url_features GROUP BY ds'))"
```

## 4. Jalankan Airflow

```bash
airflow standalone
```

Password untuk user `admin` tercetak di awal log. Kalau terlewat, buka terminal kedua:

```bash
cat airflow_lab/.airflow/simple_auth_manager_passwords.json.generated
```

Buka port 8080 dari tab **Ports**, login, lalu nyalakan DAG `phishing_etl`.
Yang muncul baru run dari `airflow dags test` tadi. Itu normal: tanggal datanya sudah
lewat, jadi scheduler tidak membuat run baru. Lihat tampilan Grid, Graph, dan log setiap task.

## 5. Backfill

Di terminal kedua (`cd airflow_lab`, `source activate.sh`), isi tanggal yang belum ada:

```bash
airflow backfill create --dag-id phishing_etl --from-date 2026-12-20 --to-date 2026-12-22 --max-active-runs 1
```

Tanggal 2026-12-20 dilewati karena sudah punya run. `--max-active-runs 1` membuat
tanggalnya diproses bergantian, karena SQLite cuma sanggup satu penulis.

## 6. Buat gagal, lalu pulihkan

1. Sembunyikan satu file:

   ```bash
   mv sample_data/urls_2026-12-21.csv sample_data/simpan.csv
   ```

2. Ulangi run 2026-12-21. Bisa lewat tombol **Clear** di UI, atau dari terminal:

   ```bash
   airflow tasks clear phishing_etl -s 2026-12-21 -e 2026-12-21 -y
   ```

   Amati: `extract` mencoba lagi dua kali, lalu merah. Task setelahnya tidak jalan.
   Baca log-nya dan temukan pesan error-nya.

3. Kembalikan file, lalu ulangi langkah **Clear** tadi:

   ```bash
   mv sample_data/simpan.csv sample_data/urls_2026-12-21.csv
   ```

4. Jalankan lagi perintah di "Lihat hasilnya". Jumlah baris 2026-12-21 tidak boleh dobel.

## 7. Jelaskan tanpa catatan

- Apa beda DAG, task, dan DAG run?
- Apa yang dilakukan scheduler?
- Kenapa task mengirim path file, bukan seluruh data, lewat XCom?
- Kapan retry membantu, dan kapan percuma?
- Apa itu backfill, dan apa bedanya dengan `catchup`?
- Kenapa `load` harus idempotent?
- Kenapa SQLite dan `airflow standalone` tidak cocok untuk production?

## Selesai

Hentikan Codespace di <https://github.com/codespaces> supaya kuota gratis tidak terpakai.
