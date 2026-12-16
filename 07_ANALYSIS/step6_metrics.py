"""Langkah 6 - hitung Precision, Recall, F1, timestamp error, order consistency.
Jalankan dari folder 07_ANALYSIS:  python step6_metrics.py
Input : event_match.csv   Output: metrics.csv, metrics_per_action.csv
"""
import itertools
import numpy as np
import pandas as pd

m = pd.read_csv("event_match.csv")
m["expected_time"] = pd.to_datetime(m["expected_time"], utc=True)
m["matched_time"] = pd.to_datetime(m["matched_time"], utc=True, errors="coerce")

def order_consistency(g):
    """Proporsi pasangan event TP yang urutan waktunya sama dengan ground truth."""
    t = g[g.classification == "TP"].sort_values("expected_event_id")
    e, d = t.expected_time.values, t.matched_time.values
    ok = tot = 0
    for i, j in itertools.combinations(range(len(t)), 2):
        if e[i] == e[j]:
            continue                      # urutan GT sama -> pasangan dilewati
        tot += 1
        ok += (d[i] < d[j]) if e[i] < e[j] else (d[i] > d[j])
    return ok / tot if tot else np.nan

def summarize(g, fp=0):
    tp = int((g.classification == "TP").sum())
    fn = int((g.classification == "FN").sum())
    p = tp / (tp + fp) if (tp + fp) else np.nan
    r = tp / (tp + fn) if (tp + fn) else np.nan
    f1 = 2 * p * r / (p + r) if (p + r) else np.nan
    err = g.loc[g.classification == "TP", "time_error_sec"]
    return dict(expected=tp + fn, TP=tp, FN=fn, FP=fp, precision=p, recall=r, F1=f1,
                median_err_sec=err.median(),
                q1_err=err.quantile(.25), q3_err=err.quantile(.75),
                max_err=err.max(), order_consistency=order_consistency(g))

# 1 baris per expected event x tool x rule (cek dulu tidak ada duplikat)
assert m.groupby(["tool", "rule", "expected_event_id"]).size().max() == 1

# --- FP: isi dict ini setelah rule FP kamu tetapkan (default 0 = belum dihitung) ---
FP = {}   # contoh: {("TSK 4.12.1 fls+mactime","A"): 3}

# 6.2 per tool x rule
rows = [dict(tool=t, rule=r, **summarize(g, FP.get((t, r), 0)))
        for (t, r), g in m.groupby(["tool", "rule"])]
pd.DataFrame(rows).round(3).to_csv("metrics.csv", index=False)

# 7.2 per tool x rule x action
rows = [dict(tool=t, rule=r, action=a, **summarize(g))
        for (t, r, a), g in m.groupby(["tool", "rule", "action_group"])]
pd.DataFrame(rows).round(3).to_csv("metrics_per_action.csv", index=False)

print(pd.read_csv("metrics.csv").to_string(index=False))
