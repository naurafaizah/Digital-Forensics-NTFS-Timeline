import argparse, hashlib, glob
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('run')
ap.add_argument('--start', required=True, help='jam mulai WIB, mis. "2026-11-26 15:40"')
ap.add_argument('--modules', required=True, help='dipisah ; atau NONE')
ap.add_argument('--ingest', required=True, help='detik, atau not_recorded')
ap.add_argument('--export', required=True, help='detik, atau not_recorded')
ap.add_argument('--tz', default='tampilan Timeline lokal Asia/Jakarta (WIB)')
ap.add_argument('--notes', default='')
a = ap.parse_args()

LOG = '06_RAW_RESULTS/autopsy_runs_log.csv'

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def load(p):
    df = pd.read_csv(p)
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={'Date/Time': 't', 'Description': 'path', 'Event Type': 'type'})
    df['utc'] = pd.to_datetime(df['t']).dt.tz_localize('Asia/Jakarta').dt.tz_convert('UTC')
    return df[['path', 'type', 'utc']].sort_values(['utc', 'path', 'type']).reset_index(drop=True)

base = glob.glob('01_BASELINE/*')[0]
hash_ok = 'YES' if sha(base) == sha('03_WORKING_COPY/DF03_working.dd') else 'NO'

csv = f'06_RAW_RESULTS/autopsy_timeline_{a.run}.csv'
cur = load(csv)
if a.run == 'R1':
    ident = 'baseline_R1'
else:
    ident = 'YES' if cur.equals(load('06_RAW_RESULTS/autopsy_timeline_R1.csv')) else 'NO'
status = 'OK' if (hash_ok == 'YES' and len(cur) > 0) else 'FAILED_KEEP_LOG'

df = pd.read_csv(LOG, dtype=str).fillna('')
i = df.index[df['replicate'] == a.run][0]
df.loc[i, ['start_local_wib', 'image_hash_ok', 'ingest_modules', 'timezone_setting',
           'ingest_sec', 'timeline_export_sec', 'rows_exported', 'csv_sha256',
           'identical_content_to_R1', 'status', 'notes']] = [
    a.start, hash_ok, a.modules, a.tz, a.ingest, a.export, str(len(cur)),
    sha(csv), ident, status, a.notes]
df.to_csv(LOG, index=False)
print(df.loc[[i]].T)
