import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

m = pd.read_csv("07_ANALYSIS/metrics_v11.csv")

order = ["Autopsy 4.23.1 Timeline",
         "TSK 4.12.1 fls+mactime",
         "TSK 4.12.1 fls+mactime + per-inode (diagnostik)"]
labels = ["Autopsy 4.23.1\nTimeline",
          "TSK 4.12.1\nfls+mactime",
          "TSK + per-inode\n(diagnostik)"]

# Pemeriksaan nilai sebelum menggambar (anti salah angka)
expected = {("A", 0): 0.667, ("A", 1): 0.833, ("A", 2): 1.0,
            ("B", 0): 0.5,   ("B", 1): 0.667, ("B", 2): 0.833}
for rule in ("A", "B"):
    sub = m[m.rule == rule].set_index("tool").loc[order]
    for i, r in enumerate(sub.recall):
        assert abs(r - expected[(rule, i)]) < 0.001, (rule, i, r)

x = np.arange(len(order))
w = 0.36
fig, ax = plt.subplots(figsize=(8.5, 5))
for rule, off, color in (("A", -w / 2, "#4C78A8"), ("B", w / 2, "#F58518")):
    sub = m[m.rule == rule].set_index("tool").loc[order]
    bars = ax.bar(x + off, sub.recall, w, label=f"Aturan {rule}", color=color)
    bars[2].set_hatch("//")   # run diagnostik dibedakan dari run utama
    for b, r, tp in zip(bars, sub.recall, sub.TP):
        ax.text(b.get_x() + b.get_width() / 2, r + 0.015,
                f"{r:.3f}".replace(".", ",") + f"\n({tp}/36)",
                ha="center", va="bottom", fontsize=9)

ax.set_ylim(0, 1.18)
ax.set_ylabel("Recall (TP / 36 event)")
ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_title("Recall event ground truth per tool dan aturan pencocokan")
ax.legend(loc="upper left")
ax.grid(axis="y", alpha=0.3)
fig.text(0.5, 0.005,
         "Batang berarsir = run diagnostik (dilaporkan terpisah dari run utama).",
         ha="center", fontsize=8)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig("07_ANALYSIS/fig_recall_per_tool_v11_regen.png", dpi=200)
print("Tersimpan: 07_ANALYSIS/fig_recall_per_tool_v11_regen.png")