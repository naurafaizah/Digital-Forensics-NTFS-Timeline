"""Hitung reproducibility rate + runtime median/IQR dari runtime_log.csv, dan bandingkan
isi baris (bukan hanya hash) antar replikasi Autopsy.
Pakai: python check_replicates.py 06_RAW_RESULTS/runtime_log.csv"""
import sys, glob, hashlib, pandas as pd
log = pd.read_csv(sys.argv[1] if len(sys.argv)>1 else 'runtime_log.csv')
rows=[]
for tool,g in log.groupby('tool'):
    ok = g[g.status=='ok']
    # reproducibility: proporsi run dengan hash output identik dengan modus
    col = 'sha256_mactime' if 'sha256_mactime' in g else 'sha256_bodyfile'
    mode = ok[col].mode().iloc[0] if len(ok) else None
    rr = (ok[col]==mode).sum()/len(g) if len(g) else float('nan')
    q1,med,q3 = ok.runtime_sec.quantile([.25,.5,.75]) if len(ok) else (None,None,None)
    rows.append(dict(tool=tool,runs=len(g),ok=len(ok),reproducibility_rate=round(rr,3),
        median_s=med,q1_s=q1,q3_s=q3,min_s=ok.runtime_sec.min(),max_s=ok.runtime_sec.max()))
out = pd.DataFrame(rows); print(out.to_string(index=False)); out.to_csv('replication_summary.csv',index=False)
# Autopsy: bandingkan kolom isi (abaikan baris/format) antar R1..R3
files = sorted(glob.glob('autopsy_timeline_R*.csv'))
if len(files)>=2:
    key=['event_type','timestamp','path','metadata_address']
    dfs=[pd.read_csv(f,dtype=str).fillna('') for f in files]
    dfs=[d.rename(columns=lambda c:c.strip()) for d in dfs]
    base=set(map(tuple,dfs[0][key].values))
    for f,d in zip(files[1:],dfs[1:]):
        s=set(map(tuple,d[key].values))
        print(f, 'identik dengan', files[0], ':', s==base, '| hanya di R1:',len(base-s),'| hanya di ini:',len(s-base))
