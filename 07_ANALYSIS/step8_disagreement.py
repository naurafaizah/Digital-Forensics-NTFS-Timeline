"""Langkah 8: disagreement matrix + >=10 disagreement cases (Autopsy GUI vs TSK CLI).
Jalankan dari 07_ANALYSIS: python step8_disagreement.py <event_match.csv> <expected_event.csv>
Ground truth = expected_event.csv (bukan output salah satu tool)."""
import sys, re, pandas as pd
mp = sys.argv[1] if len(sys.argv)>1 else 'event_match.csv'
ep = sys.argv[2] if len(sys.argv)>2 else 'expected_event.csv'
m = pd.read_csv(mp); e = pd.read_csv(ep, encoding='utf-8-sig')
m = m[m.tool.str.startswith(('Autopsy','TSK 4.12.1 fls')) & ~m.tool.str.contains('diagnostik')].copy()
m['t'] = m.tool.map(lambda s: 'AUT' if s.startswith('Autopsy') else 'TSK')
def code(n):
    x = re.search(r'code=(\w)', str(n)); return x.group(1) if x else ''
def inode(n):  # catatan: angka setelah 'inode=' di notes = JUMLAH baris pada inode itu, bukan nomor inode
    x = re.search(r'inode=(\d+)', str(n)); return x.group(1) if x else ''
m['code'] = m.notes.map(code); m['inode'] = m.notes.map(inode)
rows=[]
for (ev, rule), g in m.groupby(['expected_event_id','rule']):
    a = g[g.t=='AUT'].iloc[0]; t = g[g.t=='TSK'].iloc[0]
    cat = ('Both' if a.matched and t.matched else 'Autopsy only' if a.matched
           else 'TSK only' if t.matched else 'Neither')
    rows.append(dict(expected_event_id=ev, rule=rule, action=a.expected_action,
        expected_path=a.expected_path, expected_time=a.expected_time, category=cat,
        aut_matched=a.matched, aut_type=a.matched_event_type, aut_time=a.matched_time,
        tsk_matched=t.matched, tsk_type=t.matched_event_type, tsk_time=t.matched_time,
        tsk_code=t.code, rows_on_inode=t.inode or a.inode, tsk_source=re.search(r'sumber=(\S+)', str(t.notes)).group(1) if re.search(r'sumber=(\S+)', str(t.notes)) else ''))
d = pd.DataFrame(rows)
print('=== Disagreement matrix (event x rule) ===')
print(pd.crosstab(d.rule, d.category, margins=True))
print(pd.crosstab([d.rule, d.action], d.category))
dis = d[d.category.isin(['Autopsy only','TSK only'])].copy()
dis.insert(0,'case_id',[f'DF03-DIS-{i:02d}' for i in range(1,len(dis)+1)])
dis['unique_events'] = dis.expected_event_id.nunique()
dis.to_csv('disagreement_cases.csv', index=False)
d.to_csv('disagreement_matrix_item_level.csv', index=False)
print(f'\nJumlah disagreement case (event x rule): {len(dis)}; event unik: {dis.expected_event_id.nunique()}')
print(dis[['case_id','expected_event_id','rule','action','category','tsk_type','tsk_source','rows_on_inode']].to_string(index=False))
