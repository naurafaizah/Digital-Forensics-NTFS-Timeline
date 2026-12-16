# Replikasi Autopsy (3 extraction run) — DF03

Autopsy GUI tidak punya perintah CLI, jadi "run" = satu siklus lengkap: case baru -> add data source -> ingest -> Timeline -> export. Setting ingest HARUS sama di R1-R3 (catat di README).

Untuk R1, R2, R3 (case terpisah, working copy yang sama, hash dicek dulu):
1. New Case: `DF03_TIMELINE_R1` (lalu R2, R3) di `04_AUTOPSY_CASE`. Timezone: UTC (sesuai timezone_rule.txt).
2. Add Data Source -> `03_WORKING_COPY\DF03_working.dd`. Mulai stopwatch saat klik Finish.
3. Hentikan stopwatch saat ingest selesai DAN Timeline > List View > filter File System tampil lengkap. Catat detik.
4. Export timeline -> simpan `06_RAW_RESULTS\autopsy_timeline_R1.csv` (R2, R3 sama). Hitung `sha256sum` file CSV.
5. Tambahkan baris ke `runtime_log.csv`: `DF03-AUT-01-R1,Autopsy 4.23.1 Timeline,R1,<detik>,<jumlah baris>,<sha256>,,ok`
6. Screenshot: ingest selesai + jumlah event + nama case (bukti R1/R2/R3).
Catatan: hash CSV Autopsy bisa beda antar run karena field internal (mis. ID/urutan) -> bandingkan ISI (event_type, timestamp, path, metadata_address) dengan `check_replicates.py`; laporkan keduanya (hash match rate dan content-identical rate).
