"""Langkah 7 - tabel & grafik per action. Jalankan dari 07_ANALYSIS setelah step6_metrics.py
Input : event_match.csv, metrics_per_action.csv
Output: action_table_ruleA.csv, action_table_ruleB.csv, fig_recall_f1_per_action.png,
        fig_time_error_per_action.png, fig_disagreement.png, disagreement_matrix.csv
"""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TOOLS = {"Autopsy 4.23.1 Timeline": "Autopsy", "TSK 4.12.1 fls+mactime": "TSK fls+mactime"}  # istat = pelengkap, tidak ikut
ORDER = ["CREATE", "MODIFY", "RENAME", "COPY", "MOVE", "DELETE"]

pa = pd.read_csv("metrics_per_action.csv")
pa = pa[pa.tool.isin(TOOLS)].copy()
pa["tool"] = pa.tool.map(TOOLS)
pa["action"] = pd.Categorical(pa.action, ORDER, ordered=True)
pa = pa.sort_values(["rule", "tool", "action"])

# 7.2 tabel per action
cols = ["tool", "action", "expected", "TP", "FN", "FP", "recall", "precision", "F1", "median_err_sec"]
for r, g in pa.groupby("rule"):
    g[cols].to_csv(f"action_table_rule{r}.csv", index=False)

# 7.3 grafik recall & F1 per action (rule A dan B berdampingan)
fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharey=True)
for i, r in enumerate(["A", "B"]):
    for j, metric in enumerate(["recall", "F1"]):
        ax = axes[i][j]
        d = pa[pa.rule == r].pivot(index="action", columns="tool", values=metric)
        d.plot.bar(ax=ax, rot=0); ax.set_ylim(0, 1.05)
        ax.set_title(f"{metric} per action - rule {r}"); ax.set_xlabel("")
plt.tight_layout(); plt.savefig("fig_recall_f1_per_action.png", dpi=200); plt.close()

# grafik timestamp error (titik mentah TP)
m = pd.read_csv("event_match.csv")
m = m[m.tool.isin(TOOLS) & (m.classification == "TP")].copy()
m["tool"] = m.tool.map(TOOLS)
fig, ax = plt.subplots(figsize=(8, 4))
for k, (t, g) in enumerate(m.groupby("tool")):
    xs = [ORDER.index(a) + (k - .5) * .2 for a in g.action_group]
    ax.scatter(xs, g.time_error_sec, label=t, alpha=.6)
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels(ORDER)
ax.set_ylabel("time_error_sec"); ax.set_title("Timestamp error per action (hanya TP)"); ax.legend()
plt.tight_layout(); plt.savefig("fig_time_error_per_action.png", dpi=200); plt.close()

# 8.1 disagreement matrix (Autopsy vs TSK), per rule
rows = []
all_match = pd.read_csv("event_match.csv")
for r in ["A", "B"]:
    w = all_match[(all_match.rule == r) & all_match.tool.isin(TOOLS)]
    p = w.pivot(index="expected_event_id", columns="tool", values="classification")
    a, t = p["Autopsy 4.23.1 Timeline"] == "TP", p["TSK 4.12.1 fls+mactime"] == "TP"
    for name, mask in [("keduanya", a & t), ("Autopsy saja", a & ~t),
                       ("TSK saja", ~a & t), ("tidak keduanya", ~a & ~t)]:
        rows.append(dict(rule=r, kategori=name, jumlah=int(mask.sum()),
                         event_ids=" ".join(p.index[mask])))
dm = pd.DataFrame(rows); dm.to_csv("disagreement_matrix.csv", index=False)
print(dm[["rule", "kategori", "jumlah"]].to_string(index=False))
fig, ax = plt.subplots(figsize=(7, 4))
dm.pivot(index="kategori", columns="rule", values="jumlah").plot.bar(ax=ax, rot=0)
ax.set_title("Disagreement category: Autopsy vs TSK"); ax.set_ylabel("jumlah expected event")
plt.tight_layout(); plt.savefig("fig_disagreement.png", dpi=200); plt.close()
