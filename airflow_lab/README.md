# Latihan Airflow: pipeline URL phishing

Pipeline harian yang membaca CSV URL, membuang baris tidak lengkap, membuat 9 fitur
dari `src/features.py`, menyimpannya ke SQLite, lalu memeriksa jumlah barisnya.

```text
extract -> transform -> load -> quality_check
```

Data di `sample_data/` adalah data buatan (domain `.example` dan IP dokumentasi),
bukan dataset asli. Label: `1` = phishing, `0` = sah.

Ini versi yang sudah selesai. Kerangka kosongnya ada di commit `cb2b7cb`. Untuk
mengerjakannya lagi dari awal di branch terpisah:

```bash
git switch -c latihan-ulang cb2b7cb
```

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

## 2. Kenali kodenya

- `etl.py` berisi semua logika: aturan data di atas, lalu isi setiap task.
- `dags/phishing_etl.py` hanya mengatur urutan task, jadwal, dan retry.

Aturan datanya:

- Baris dibuang kalau url-nya kosong atau rusak, atau label-nya bukan `0` atau `1`.
- Run dihentikan kalau lebih dari separuh baris terbuang, atau tidak ada baris tersisa.
  Data lama di database tidak berubah.
- File ditolak kalau kolom `url` atau `label` tidak ada, atau jumlah kolom satu baris salah.
- Baris yang sama persis tidak dibuang.

## 3. Jalankan tes dan coba satu tanggal

```bash
python -m unittest discover -s tests -v
```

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
Yang muncul baru run dari `airflow dags test` tadi. Itu normal: scheduler tidak membuat
run baru karena sudah melewati `end_date` di file DAG. Lihat tampilan Grid, Graph, dan log
setiap task.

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

   Jangan pakai **Trigger** untuk ini. Clear mengulang run tanggal yang sudah ada,
   sedangkan Trigger membuat run baru yang tidak punya file datanya.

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
- Apa itu `ds`?
- Apa beda retry, Clear, dan Trigger?
- Kapan retry membantu, dan kapan percuma?
- Apa itu backfill, dan apa bedanya dengan `catchup`?
- Kenapa `load` harus idempotent?
- Kenapa SQLite dan `airflow standalone` tidak cocok untuk production?

## Selesai

Hentikan Codespace di <https://github.com/codespaces> supaya kuota gratis tidak terpakai.
