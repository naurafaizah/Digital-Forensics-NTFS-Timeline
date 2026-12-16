import pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

m = pd.read_csv('07_ANALYSIS/event_match.csv')
m = m[m.tool.str.contains('fls|Autopsy')].copy()
m['t'] = m.tool.map(lambda s: 'Autopsy' if 'Autopsy' in s else 'TSK')
OUT = '07_ANALYSIS/figures/'
ACTIONS = ['CREATE', 'MODIFY', 'RENAME', 'COPY', 'MOVE', 'DELETE']

def prf(g):
    tp = int(g.matched.sum()); n = len(g); fn = n - tp
    fp = int((g.classification == 'FP').sum()) if 'classification' in g else 0
    p = tp / (tp + fp) if tp + fp else np.nan
    r = tp / (tp + fn) if tp + fn else np.nan
    f = 2 * p * r / (p + r) if tp else 0.0
    return pd.Series({'tp': tp, 'fn': fn, 'fp': fp, 'precision': p, 'recall': r, 'f1': f})

# Gambar 1: recall total per tool dan aturan (menjawab RQ1)
a = m.groupby(['rule', 't']).apply(prf, include_groups=False).reset_index()
a.to_csv('06_RAW_RESULTS/metrics_regen.csv', index=False)
fig, ax = plt.subplots(figsize=(6, 4))
w = 0.35
for i, tool in enumerate(['Autopsy', 'TSK']):
    d = a[a.t == tool].sort_values('rule')
    ax.bar(np.arange(len(d)) + i * w, d.recall, w, label=tool)
ax.set_xticks(np.arange(2) + w / 2); ax.set_xticklabels(['Aturan A', 'Aturan B'])
ax.set_ylim(0, 1.05); ax.set_ylabel('Event recall'); ax.legend()
ax.set_title('Recall event ground truth (36 event)')
fig.tight_layout(); fig.savefig(OUT + 'fig1_recall_per_tool.png', dpi=200); plt.close(fig)

# Gambar 2: F1 per aksi, per tool, per aturan
b = m.groupby(['rule', 't', 'action_group']).apply(prf, include_groups=False).reset_index()
b.to_csv('06_RAW_RESULTS/metrics_per_action.csv', index=False)
fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
for ax, rule in zip(axes, ['A', 'B']):
    for i, tool in enumerate(['Autopsy', 'TSK']):
        d = b[(b.rule == rule) & (b.t == tool)].set_index('action_group').reindex(ACTIONS)
        ax.bar(np.arange(6) + i * w, d.f1, w, label=tool)
    ax.set_xticks(np.arange(6) + w / 2); ax.set_xticklabels(ACTIONS, rotation=30)
    ax.set_title(f'F1 per aksi - Aturan {rule}'); ax.set_ylim(0, 1.05)
axes[0].set_ylabel('F1'); axes[0].legend()
fig.tight_layout(); fig.savefig(OUT + 'fig2_f1_per_action.png', dpi=200); plt.close(fig)

# Gambar 3: timestamp error pada TP (semua titik)
tp = m[m.matched == 1].copy()
fig, ax = plt.subplots(figsize=(7, 4))
for i, tool in enumerate(['Autopsy', 'TSK']):
    d = tp[tp.t == tool]
    x = d.action_group.map({a_: j for j, a_ in enumerate(ACTIONS)}) + (i - 0.5) * 0.15
    ax.scatter(x, d.time_error_sec, label=tool, alpha=0.6)
ax.set_xticks(range(6)); ax.set_xticklabels(ACTIONS, rotation=30)
ax.set_ylabel('|error| detik'); ax.set_title('Timestamp error pada TP'); ax.legend()
ax.set_ylim(-0.5, max(2.5, tp.time_error_sec.max() + 0.5))
fig.tight_layout(); fig.savefig(OUT + 'fig3_timestamp_error.png', dpi=200); plt.close(fig)

# Gambar 4: kategori disagreement per aturan
p = m.pivot_table(index=['expected_event_id', 'action_group', 'rule'],
                  columns='t', values='matched', aggfunc='max').reset_index()
p['kategori'] = p.apply(lambda r: 'keduanya' if r.Autopsy and r.TSK else
                        'Autopsy saja' if r.Autopsy else 'TSK saja' if r.TSK
                        else 'tidak keduanya', axis=1)
c = pd.crosstab(p.rule, p.kategori).reindex(columns=['keduanya', 'Autopsy saja', 'TSK saja', 'tidak keduanya'], fill_value=0)
ax = c.plot(kind='bar', stacked=True, figsize=(6, 4), rot=0)
ax.set_xlabel('Aturan matching'); ax.set_ylabel('Jumlah event'); ax.set_title('Kategori disagreement GUI vs CLI')
plt.tight_layout(); plt.savefig(OUT + 'fig4_disagreement.png', dpi=200); plt.close()
print('selesai:', OUT)
