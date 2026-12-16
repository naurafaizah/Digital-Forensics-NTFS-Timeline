"""Langkah 7 (rule v1.1) - tabel & grafik per action + disagreement matrix.
Jalankan dari 07_ANALYSIS setelah match_and_metrics_v11.py:  python3 step7_per_action_v11.py
Input : event_match_v11.csv, metrics_per_action_v11.csv, metrics_v11.csv
Output: action_table_v11_rule{A,B}.csv, disagreement_matrix_v11.csv,
        fig_recall_per_tool_v11.png, fig_recall_per_action_v11.png,
        fig_time_error_per_action_v11.png, fig_disagreement_v11.png
"""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AU, TS = "Autopsy 4.23.1 Timeline", "TSK 4.12.1 fls+mactime"
DG = "TSK 4.12.1 fls+mactime + per-inode (diagnostik)"
SHORT = {AU: "Autopsy", TS: "TSK fls -r", DG: "TSK per-inode (diagnostik)"}
ORDER = ["CREATE", "MODIFY", "RENAME", "COPY", "MOVE", "DELETE"]

met = pd.read_csv("metrics_v11.csv")
pa = pd.read_csv("metrics_per_action_v11.csv")
em = pd.read_csv("event_match_v11.csv")
pa["action"] = pd.Categorical(pa.action, ORDER, ordered=True)
pa["tool"] = pa.tool.map(SHORT)

# 7.2 tabel per action (Recall; FP tidak terikat ke action pada rule v1.1)
cols = ["tool", "action", "expected", "TP", "FN", "recall", "median_err_sec"]
for r, g in pa.groupby("rule"):
    g.sort_values(["tool", "action"])[cols].to_csv(f"action_table_v11_rule{r}.csv", index=False)

# Figure 1 (RQ1): recall per tool, rule A vs B
fig, ax = plt.subplots(figsize=(8, 4))
d = met.assign(tool=met.tool.map(SHORT)).pivot(index="tool", columns="rule", values="recall")
d.plot.bar(ax=ax, rot=15); ax.set_ylim(0, 1.05); ax.set_ylabel("Recall")
ax.set_title("Event recall per tool (rule A vs B)")
for c in ax.containers: ax.bar_label(c, fmt="%.2f", fontsize=8)
plt.tight_layout(); plt.savefig("fig_recall_per_tool_v11.png", dpi=200); plt.close()

# Figure 2: recall per action
fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
for ax, r in zip(axes, ["A", "B"]):
    pa[pa.rule == r].pivot(index="action", columns="tool", values="recall").plot.bar(ax=ax, rot=0)
    ax.set_ylim(0, 1.05); ax.set_title(f"Recall per action - rule {r}"); ax.set_xlabel("")
plt.tight_layout(); plt.savefig("fig_recall_per_action_v11.png", dpi=200); plt.close()

# Figure 3: timestamp error (titik mentah TP)
tp = em[em.classification == "TP"].copy(); tp["tool"] = tp.tool.map(SHORT)
fig, ax = plt.subplots(figsize=(8, 4))
for k, (t, g) in enumerate(tp.groupby("tool")):
    ax.scatter([ORDER.index(a) + (k - 1) * .2 for a in g.action_group], g.time_error_sec, label=t, alpha=.6)
ax.set_xticks(range(6)); ax.set_xticklabels(ORDER); ax.set_ylabel("time_error_sec")
ax.set_title("Timestamp error per action (hanya TP)"); ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig("fig_time_error_per_action_v11.png", dpi=200); plt.close()

# 8.1 disagreement matrix: Autopsy vs TSK (run utama)
rows = []
for r in ["A", "B"]:
    p = em[(em.rule == r) & em.tool.isin([AU, TS])].pivot(
        index="expected_event_id", columns="tool", values="classification")
    a, t = p[AU] == "TP", p[TS] == "TP"
    act = em.drop_duplicates("expected_event_id").set_index("expected_event_id").action_group
    for name, mask in [("keduanya", a & t), ("Autopsy saja", a & ~t), ("TSK saja", ~a & t), ("tidak keduanya", ~a & ~t)]:
        ids = list(p.index[mask])
        rows.append(dict(rule=r, kategori=name, jumlah=len(ids),
                         aksi=", ".join(f"{k}:{v}" for k, v in act[ids].value_counts().items()),
                         event_ids=" ".join(ids)))
dm = pd.DataFrame(rows); dm.to_csv("disagreement_matrix_v11.csv", index=False)
print(dm[["rule", "kategori", "jumlah", "aksi"]].to_string(index=False))
fig, ax = plt.subplots(figsize=(7, 4))
dm.pivot(index="kategori", columns="rule", values="jumlah").plot.bar(ax=ax, rot=0)
ax.set_ylabel("jumlah expected event"); ax.set_title("Disagreement: Autopsy vs TSK (run utama)")
plt.tight_layout(); plt.savefig("fig_disagreement_v11.png", dpi=200); plt.close()
