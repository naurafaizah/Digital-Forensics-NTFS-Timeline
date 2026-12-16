import pandas as pd
m = pd.read_csv('07_ANALYSIS/event_match.csv')
m = m[m.tool.str.contains('fls|Autopsy')].copy()
m['t'] = m.tool.map(lambda s: 'AUT' if 'Autopsy' in s else 'TSK')

p = m.pivot_table(index=['expected_event_id','action_group','rule'],
                  columns='t', values='matched', aggfunc='max').reset_index()
def cat(r):
    a, t = r.AUT, r.TSK
    return ('keduanya' if a and t else 'Autopsy saja' if a
            else 'TSK saja' if t else 'tidak keduanya')
p['kategori'] = p.apply(cat, axis=1)

mat = pd.crosstab([p.rule, p.action_group], p.kategori)
mat.to_csv('06_RAW_RESULTS/disagreement_matrix.csv')
print(mat)

tsk = m[(m.t == 'TSK') & (m.matched == 1)][
    ['expected_event_id','rule','matched_event_type','matched_time','notes']]
cases = p[p.kategori != 'keduanya'].merge(tsk, on=['expected_event_id','rule'], how='left')
cases['deleted_status'] = 'deleted ($OrphanFiles)'
cases['filter_autopsy'] = 'File System; 2026-08-12'
cases.to_csv('06_RAW_RESULTS/disagreement_cases.csv', index=False)
print(len(cases), 'kasus disagreement/gagal tersimpan')
