import pandas as pd, re
c = pd.read_csv('06_RAW_RESULTS/disagreement_cases.csv')
c = c[c.kategori == 'TSK saja'].copy()
mt = pd.read_csv('05_TSK_OUTPUT/mactime_timeline.csv')
ATTR = {'128': '$STANDARD_INFORMATION', '48': '$FILE_NAME'}
LET = {'Accessed': 'a', 'Changed': 'c', 'Modified': 'm', 'Created': 'b'}

rows = []
for _, r in c.iterrows():
    inode = re.search(r'inode=(\d+)', str(r.notes)).group(1)
    hit = mt[(mt.Meta.str.startswith(inode + '-')) & (mt.Date == r.matched_time)]
    letter = LET.get(r.matched_event_type, '?')
    hit = hit[hit.Type.str.contains(letter, regex=False)]
    attrs = sorted({ATTR.get(x.split('-')[1], x) for x in hit.Meta})
    rows.append({'expected_event_id': r.expected_event_id, 'aksi': r.action_group,
                 'aturan': r.rule, 'inode': inode,
                 'tsk_timestamp': r.matched_time, 'tsk_tipe': r.matched_event_type,
                 'atribut_sumber': ';'.join(attrs) or 'TIDAK DITEMUKAN',
                 'autopsy_event_pada_waktu_itu': 'tidak ada (24 event = 4 timestamp x 6 file)'})
out = pd.DataFrame(rows)
out.to_csv('06_RAW_RESULTS/disagreement_evidence.csv', index=False)
print(out.to_string())
