import pandas as pd, sys, hashlib

LOG = '06_RAW_RESULTS/autopsy_runs_log.csv'
run = sys.argv[1]                       # contoh: R1
csv = f'06_RAW_RESULTS/autopsy_timeline_{run}.csv'

vals = {
 'start_local_wib': '2026-11-26 15:00',            # ganti
 'image_hash_ok': 'YES',
 'ingest_modules': 'NONE',
 'timezone_setting': 'tampilan Timeline lokal Asia/Jakarta (WIB)',
 'ingest_sec': '30',
 'timeline_export_sec': '2',
 'identical_content_to_R1': 'baseline_R1' if run == 'R1' else '',
 'status': 'OK',
 'notes': 'ekspor native Export selected rows to CSV',
}

h = hashlib.sha256(open(csv, 'rb').read()).hexdigest()
rows = sum(1 for _ in open(csv, encoding='utf-8-sig')) - 1

df = pd.read_csv(LOG, dtype=str).fillna('')
i = df.index[df['replicate'] == run][0]
for k, v in vals.items():
    df.loc[i, k] = v
df.loc[i, 'csv_sha256'] = h
df.loc[i, 'rows_exported'] = str(rows)
df.to_csv(LOG, index=False)
print(df.loc[[i]].T)
