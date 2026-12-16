import pandas as pd

n = pd.read_csv('07_ANALYSIS/normalized_events_istat.csv')
e = pd.read_csv('02_GROUND_TRUTH/expected_event.csv', encoding='utf-8-sig')
m = pd.read_csv('07_ANALYSIS/object_inode_map.csv')   # object_id, role, inode, name_source

# Identitas objek lewat nama file (kasus: case0N.txt dan case0N_copy.txt)
n['name'] = n.path.str.split('/').str[-1]
n['obj'] = n.name.str.extract(r'case0([1-6])')[0]
n['role'] = n.name.str.contains('_copy').map({True: 'copy', False: 'original'})
n = n[n.obj.notna()].copy()

n['code'] = n.action_candidate.map({'create_candidate': 'b', 'modify_candidate': 'm',
                                     'mft_change_candidate': 'c', 'access_only': 'a'})
n['t'] = pd.to_datetime(n.timestamp_utc, utc=True)
e['t'] = pd.to_datetime(e.event_time_utc, utc=True)
e['obj'] = e.object_id.str[-1]

# Hanya b/m/c; duplikasi $SI/$FN pada waktu sama dihitung satu kali
bmc = n[n.code.isin(['b', 'm', 'c'])].drop_duplicates(subset=['tool', 'obj', 'role', 'code', 't'])

def dalam_window(r):
    return ((e[e.obj == r.obj].t - r.t).abs() <= pd.Timedelta(seconds=2)).any()

bmc['dalam_window'] = bmc.apply(dalam_window, axis=1)
fp = bmc[~bmc.dalam_window]

print('Kandidat b/m/c unik   :', len(bmc))
print('  per role            :', bmc.groupby('role').size().to_dict())
print('Kandidat access-only  :', (n.code == 'a').sum(), '(dilaporkan terpisah)')
print('FP                    :', len(fp))
fp.to_csv('06_RAW_RESULTS/fp_candidates_istat.csv', index=False)