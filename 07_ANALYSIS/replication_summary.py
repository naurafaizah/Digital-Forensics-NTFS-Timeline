import pandas as pd

tsk = pd.read_csv('06_RAW_RESULTS/tsk_runs_log.csv')
aut = pd.read_csv('06_RAW_RESULTS/autopsy_runs_log.csv')

def ident(s):
    return s.isin(['YES', 'baseline_R1']).sum()

rows = []
t = tsk.copy()
rows.append({'tool': 'TSK fls+mactime', 'runs': len(t),
             'ok_runs': int((t.status == 'OK').sum()),
             'identical_runs': int(ident(t.identical_to_R1)),
             'reproducibility_rate': round(ident(t.identical_to_R1) / len(t), 3),
             'runtime_metric': 'total_sec',
             'median_sec': round(t.total_sec.median(), 3),
             'min_sec': round(t.total_sec.min(), 3),
             'max_sec': round(t.total_sec.max(), 3)})

a = aut.copy()
a['ingest_sec'] = pd.to_numeric(a.ingest_sec, errors='coerce')
a['timeline_export_sec'] = pd.to_numeric(a.timeline_export_sec, errors='coerce')
a['total_sec'] = a.ingest_sec + a.timeline_export_sec
rows.append({'tool': 'Autopsy Timeline', 'runs': len(a),
             'ok_runs': int((a.status == 'OK').sum()),
             'identical_runs': int(ident(a.identical_content_to_R1)),
             'reproducibility_rate': round(ident(a.identical_content_to_R1) / len(a), 3),
             'runtime_metric': 'ingest_sec+export_sec',
             'median_sec': round(a.total_sec.median(), 3),
             'min_sec': round(a.total_sec.min(), 3),
             'max_sec': round(a.total_sec.max(), 3)})

out = pd.DataFrame(rows)
out.to_csv('06_RAW_RESULTS/replication_summary.csv', index=False)
print(out.T)
