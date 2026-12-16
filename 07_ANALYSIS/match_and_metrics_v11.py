"""DF03 - pencocokan event + metrik Langkah 6 dengan Event Matching Rule v1.1
Jalankan dari 07_ANALYSIS:
    python3 match_and_metrics_v11.py
(atau beri path: --autopsy ... --mactime ... --mactime-diag ... --expected ...)

SEBELUM menjalankan, arsipkan hasil v1.0 (jangan ditimpa):
    cp event_match.csv event_match_v1.0.csv ; cp metrics.csv metrics_v1.0.csv
    cp metrics_per_action.csv metrics_per_action_v1.0.csv

Output (semua bersufiks _v11): object_inode_map.csv (tanpa sufiks), event_match_v11.csv,
metrics_v11.csv, metrics_per_action_v11.csv, candidates_all_v11.csv, fp_candidates_v11.csv
"""
import argparse, itertools, re
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--autopsy", default="../06_RAW_RESULTS/autopsy_timeline.csv")
ap.add_argument("--mactime", default="../05_TSK_OUTPUT/mactime_timeline.csv")
ap.add_argument("--mactime-diag", default="../05_TSK_OUTPUT/mactime_diag.csv")
ap.add_argument("--expected", default="../02_GROUND_TRUTH/expected_event.csv")
a = ap.parse_args()

# ---------------- parameter rule v1.1 ----------------
WINDOW = 2.0                                   # butir 2 (detik)
TYPE_ORDER = {"b": 0, "m": 1, "c": 2, "a": 3}  # butir 6 (tie-break)
RULE_B = {"CREATE": "b", "MODIFY": "m", "RENAME": "c",
          "MOVE": "c", "DELETE": "c", "COPY": "b"}   # butir 4
AUTOPSY_TYPE = {"File Created": "b", "File Modified": "m",
                "File Accessed": "a", "File Changed": "c"}
T_AUTOPSY = "Autopsy 4.23.1 Timeline"
T_TSK = "TSK 4.12.1 fls+mactime"
T_DIAG = "TSK 4.12.1 fls+mactime + per-inode (diagnostik)"
ACTIONS = ["CREATE", "MODIFY", "RENAME", "COPY", "MOVE", "DELETE"]

def clean_path(p):
    p = re.sub(r" \(deleted.*?\)$", "", str(p).strip().strip('"'))
    p = re.sub(r" \(\$FILE_NAME\)$", "", p)
    return p
def is_fn(p): return "($FILE_NAME)" in str(p)

# ---------------- baca ground truth ----------------
exp = pd.read_csv(a.expected, encoding="utf-8-sig")
exp["t"] = pd.to_datetime(exp.event_time_utc, utc=True)

# ---------------- baca kandidat: TSK (mactime) ----------------
def read_mactime(path, tool):
    m = pd.read_csv(path)
    rows = []
    for _, r in m.iterrows():
        meta = str(r["Meta"]);  p = r["File Name"]
        if not re.match(r"^\d+-\d+-\d+$", meta): continue
        t = pd.to_datetime(r["Date"], utc=True)
        for ch in str(r["Type"]):
            if ch in "macb":
                rows.append(dict(tool=tool, inode=int(meta.split("-")[0]), attr=meta.split("-")[1],
                                 ts_type=ch, time=t, path=clean_path(p),
                                 src="$FN" if is_fn(p) else "$SI/data"))
    return pd.DataFrame(rows)

tsk = read_mactime(a.mactime, T_TSK)
try:
    diag_extra = read_mactime(a.mactime_diag, T_DIAG)
except FileNotFoundError:
    diag_extra = pd.DataFrame(columns=tsk.columns)
diag = pd.concat([tsk.assign(tool=T_DIAG), diag_extra], ignore_index=True).drop_duplicates(
    subset=["inode", "attr", "ts_type", "time", "path", "src"])

# ---------------- baca kandidat: Autopsy ----------------
raw = pd.read_csv(a.autopsy, header=None, dtype=str, keep_default_na=False, index_col=False)
hdr = next(i for i in range(len(raw)) if "event_type" in [c.strip() for c in raw.iloc[i]])
cols = [c.strip() for c in raw.iloc[hdr]]
au = raw.iloc[hdr + 1:].copy(); au.columns = cols
au = au[au.event_type.isin(AUTOPSY_TYPE)]
autopsy = pd.DataFrame(dict(
    tool=T_AUTOPSY, inode=au.metadata_address.str.split("-").str[0].astype(int),
    attr=au.metadata_address.str.split("-").str[1], ts_type=au.event_type.map(AUTOPSY_TYPE),
    time=pd.to_datetime(au.timestamp, utc=True),
    path=au.path.str.replace(r"^/img_[^/]+", "", regex=True), src="$SI/data")).reset_index(drop=True)

# ---------------- object_inode_map (butir 1): dari NAMA, bukan timestamp ----------------
names = pd.concat([diag[["inode", "path"]]]).drop_duplicates()
names["base"] = names.path.str.split("/").str[-1]
objs, mp = exp.object_id.unique(), []
for o in objs:
    g = exp[exp.object_id == o]
    orig = g[g.event_type == "RENAME"].destination_path.iloc[0].split("/")[-1]
    assert orig == g[g.event_type == "MOVE"].destination_path.iloc[0].split("/")[-1]
    cp = g[g.event_type == "COPY"].destination_path.iloc[0].split("/")[-1]
    for role, nm in [("original", orig), ("copy", cp)]:
        ino = names[names.base == nm].inode.unique()
        assert len(ino) == 1, f"inode {nm}: {ino}"
        mp.append(dict(object_id=o, role=role, name=nm, inode=int(ino[0]),
                       name_source="mactime_timeline.csv" if role == "original" else "mactime_diag.csv / istat"))
omap = pd.DataFrame(mp); omap.to_csv("object_inode_map.csv", index=False)
inode_of = {(r.object_id, r.role): r.inode for r in omap.itertuples()}
target_inodes = set(omap.inode)

# ---------------- pencocokan ----------------
def match(cands, tool, rule):
    rows = []
    for e in exp.itertuples():
        role = "copy" if e.event_type == "COPY" else "original"
        ino = inode_of[(e.object_id, role)]
        c = cands[cands.inode == ino].copy()
        c["err"] = (c.time - e.t).abs().dt.total_seconds()
        c = c[c.err <= WINDOW]
        if rule == "B": c = c[c.ts_type == RULE_B[e.event_type]]
        base = dict(expected_event_id=e.event_id, expected_action=e.event_type,
                    expected_path=e.destination_path if e.event_type in ("COPY",) else
                    (e.destination_path if isinstance(e.destination_path, str) else e.source_path),
                    expected_time=e.event_time_utc, tool=tool, action_group=e.event_type,
                    rule=rule, rule_version="1.1", object_id=e.object_id, target_inode=ino)
        if len(c):
            c["o"] = c.ts_type.map(TYPE_ORDER); b = c.sort_values(["err", "o"]).iloc[0]
            rows.append(dict(**base, matched=1, matched_event_type=b.ts_type, matched_path=b.path,
                             matched_time=b.time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             time_error_sec=b.err, classification="TP", used=(b.inode, b.time),
                             notes=f"{len(c)} kandidat; tipe={b.ts_type}; sumber={b.src}"))
        else:
            n_ino = (cands.inode == ino).sum()
            rows.append(dict(**base, matched=0, classification="FN", used=None,
                             notes=("inode tidak muncul pada output tool" if n_ino == 0
                                    else f"tidak ada kandidat sesuai rule; baris pada inode={n_ino}")))
    return pd.DataFrame(rows)

def fp_candidates(cands, tool, rule, tp_used):
    """butir 7: kandidat unik (inode,waktu) b/m/c pada inode target, di luar +/-2 s dari event objek itu."""
    out, seen = [], set()
    for r in cands[cands.inode.isin(target_inodes) & cands.ts_type.isin(list("bmc"))].itertuples():
        key = (r.inode, r.time)
        if key in seen: continue
        seen.add(key)
        obj = omap[omap.inode == r.inode].object_id.iloc[0]
        et = exp[exp.object_id == obj].t
        near = ((et - r.time).abs().dt.total_seconds() <= WINDOW).any()
        if not near and key not in tp_used:
            out.append(dict(tool=tool, rule=rule, inode=r.inode, time=r.time, ts_type=r.ts_type, path=r.path))
    return pd.DataFrame(out)

def order_consistency(g):
    t = g[g.classification == "TP"].copy()
    t["mt"] = pd.to_datetime(t.matched_time, utc=True); t["et"] = pd.to_datetime(t.expected_time, utc=True)
    t = t.sort_values("expected_event_id"); e, d = t.et.values, t.mt.values; ok = tot = 0
    for i, j in itertools.combinations(range(len(t)), 2):
        if e[i] == e[j]: continue
        tot += 1; ok += (d[i] < d[j]) if e[i] < e[j] else (d[i] > d[j])
    return ok / tot if tot else np.nan

def summarize(g, fp=None):
    tp = int((g.classification == "TP").sum()); fn = int((g.classification == "FN").sum())
    r = tp / (tp + fn) if tp + fn else np.nan
    d = dict(expected=tp + fn, TP=tp, FN=fn, recall=r)
    if fp is not None:
        p = tp / (tp + fp) if tp + fp else np.nan
        d.update(FP=fp, precision=p, F1=(2 * p * r / (p + r)) if p + r else np.nan)
    err = g.loc[g.classification == "TP", "time_error_sec"]
    d.update(median_err_sec=err.median(), q1_err=err.quantile(.25), q3_err=err.quantile(.75),
             max_err=err.max(), order_consistency=order_consistency(g))
    return d

all_match, met, per_act, fps, cand_rows = [], [], [], [], []
for tool, cands in [(T_AUTOPSY, autopsy), (T_TSK, tsk), (T_DIAG, diag)]:
    cand_rows.append(cands[cands.inode.isin(target_inodes)])
    for rule in ["A", "B"]:
        m = match(cands, tool, rule)
        used = set(x for x in m.used if x is not None)
        fp = fp_candidates(cands, tool, rule, used)
        acc = cands[cands.inode.isin(target_inodes) & (cands.ts_type == "a")][["inode", "time"]].drop_duplicates()
        acc_unused = sum((i, t) not in used for i, t in zip(acc.inode, acc.time))
        met.append(dict(tool=tool, rule=rule, **summarize(m, len(fp)), access_only_unmatched=acc_unused))
        for act, g in m.groupby("action_group"):
            per_act.append(dict(tool=tool, rule=rule, action=act, **summarize(g)))
        all_match.append(m.drop(columns="used")); fps.append(fp)

pd.concat(all_match).to_csv("event_match_v11.csv", index=False)
pd.DataFrame(met).round(3).to_csv("metrics_v11.csv", index=False)
pd.DataFrame(per_act).round(3).to_csv("metrics_per_action_v11.csv", index=False)
pd.concat(cand_rows).drop_duplicates().to_csv("candidates_all_v11.csv", index=False)
pd.concat(fps).to_csv("fp_candidates_v11.csv", index=False)
print(omap.to_string(index=False)); print()
print(pd.read_csv("metrics_v11.csv").to_string(index=False))
