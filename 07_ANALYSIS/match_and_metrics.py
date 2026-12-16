"""
Langkah 5-6 DF03: matching event + metrik (precision, recall, F1, time error, order consistency).
Pakai:  python3 match_and_metrics.py --replicate R1
Input : expected_event.csv, normalized_events.csv (hasil Langkah 4)
Output: event_match.csv, metrics.csv, metrics_per_action.csv, unmatched_candidates.csv
"""
import argparse, re, itertools
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--expected", default="expected_event.csv")
ap.add_argument("--normalized", default="normalized_events.csv")
ap.add_argument("--replicate", default="R1")
ap.add_argument("--window", type=float, default=2.0)   # toleransi +/- detik (event_matching_rule.txt)
ap.add_argument("--outdir", default="07_ANALYSIS")
a = ap.parse_args()

# ---------- ATURAN (harus sama dengan 00_README/event_matching_rule.txt) ----------
# Pemetaan STRICT: tipe timestamp MACB -> aksi yang boleh dicocokkan
TYPE_MAP = {"b": {"CREATE", "COPY"}, "m": {"MODIFY"}, "c": {"RENAME", "MOVE", "DELETE"}}  # 'a' tidak dipetakan
CODE = {"Created": "b", "Modified": "m", "Accessed": "a", "Changed": "c"}

# ---------- 1. Baca data ----------
exp = pd.read_csv(a.expected, encoding="utf-8-sig")
exp["t"] = pd.to_datetime(exp["event_time_utc"], utc=True)
exp["action"] = exp["event_type"]
base = lambda p: str(p).split("/")[-1] if pd.notna(p) else ""
exp["exp_path"] = exp["destination_path"].where(exp["destination_path"].notna(), exp["source_path"])

# Nama "akhir" tiap objek = tujuan event non-COPY terakhir (MFT hanya menyimpan nama terkini)
final_name = {}
for obj, g in exp[(exp.action != "COPY") & exp.destination_path.notna()].sort_values("t").groupby("object_id"):
    final_name[obj] = base(g.iloc[-1]["destination_path"])
def expected_name(r):   # COPY = file berbeda (nama salinan), lainnya = nama akhir objek
    return base(r["destination_path"]) if r["action"] == "COPY" else final_name[r["object_id"]]
exp["ref_name"] = exp.apply(expected_name, axis=1)

ev = pd.read_csv(a.normalized)
ev["t"] = pd.to_datetime(ev["timestamp_utc"], utc=True)
ev["code"] = ev["event_type"].str.replace("File ", "", regex=False).map(CODE)
ev["inode"] = ev["notes"].str.extract(r"meta=(\d+)-")[0]
ev["is_fn"] = ev["notes"].str.contains("FILE_NAME", na=False)
ev["name"] = ev["path"].map(base)

# ---------- 2. Scope + dedup (satu event logis = inode+code+waktu) ----------
t0, t1 = exp.t.min() - pd.Timedelta(seconds=a.window), exp.t.max() + pd.Timedelta(seconds=a.window)
all_names = set(exp.ref_name) | {base(p) for p in exp.source_path.dropna()} | {base(p) for p in exp.destination_path.dropna()}
ev = ev[ev.name.isin(all_names) & ev.t.between(t0, t1)].copy()
ev = ev.sort_values(["tool", "inode", "code", "t", "is_fn"]).drop_duplicates(["tool", "inode", "code", "t"], keep="first")

# ---------- 3. Matching ----------
rows, used = [], set()
for tool, tev in ev.groupby("tool"):
    for _, e in exp.sort_values("t").iterrows():
        for level in ("strict", "relaxed"):
            c = tev[(tev.name == e.ref_name) & ((tev.t - e.t).abs() <= pd.Timedelta(seconds=a.window))]
            if level == "strict":
                c = c[pd.Series([e.action in TYPE_MAP.get(k, set()) for k in c.code], index=c.index, dtype=bool)]
            c = c.assign(err=(c.t - e.t).abs().dt.total_seconds()).sort_values(["err", "is_fn", "event_id"])
            m = c.iloc[0] if len(c) else None
            if m is not None and level == "strict":
                used.add((tool, m.event_id))
            rows.append(dict(
                case_id=f"DF03-TML-{e.object_id[-2:]}-{a.replicate}", replicate=a.replicate, level=level,
                expected_event_id=e.event_id, expected_action=e.action, action_group=e.action,
                expected_path=e.exp_path, expected_time=e.event_time_utc, tool=tool,
                matched=int(m is not None),
                matched_event_type=m.event_type if m is not None else "",
                matched_path=m.path if m is not None else "",
                matched_time=m.t.strftime("%Y-%m-%dT%H:%M:%SZ") if m is not None else "",
                time_error_sec=m.err if m is not None else None,
                path_match=int(m is not None), tp=int(m is not None), fn=int(m is None), fp=0,
                n_candidates=len(c),
                notes=("kandidat: " + ";".join(c.event_id)) if len(c) > 1 else ""))
em = pd.DataFrame(rows)

# FP (strict): event logis in-scope, tipe terpetakan ke suatu aksi, tapi tidak dipakai match mana pun
mappable = ev[ev.code.isin(TYPE_MAP)]
unm = mappable[[(r.tool, r.event_id) not in used for r in mappable.itertuples()]]
unm[["tool", "event_id", "event_type", "path", "timestamp_utc", "notes"]].to_csv(f"{a.outdir}/unmatched_candidates.csv", index=False)
fp_by_tool = unm.groupby("tool").size().to_dict()
em.to_csv(f"{a.outdir}/event_match.csv", index=False)

# ---------- 4. Metrik ----------
def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else float("nan"); r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if p + r else float("nan"); return p, r, f

def order_consistency(df):
    d = df[df.matched == 1].copy()
    d["et"] = pd.to_datetime(d.expected_time); d["mt"] = pd.to_datetime(d.matched_time)
    conc = disc = tie = 0
    for (_, x), (_, y) in itertools.combinations(d.sort_values("et").iterrows(), 2):
        if y.mt > x.mt: conc += 1
        elif y.mt < x.mt: disc += 1
        else: tie += 1
    n = conc + disc + tie
    return conc, disc, tie, (conc / n if n else float("nan"))

mrows, arows = [], []
for tool, g in em.groupby("tool"):
    for level, h in g.groupby("level"):
        tp, fn = int(h.tp.sum()), int(h.fn.sum())
        fp = fp_by_tool.get(tool, 0) if level == "strict" else None
        p, r, f = prf(tp, fp or 0, fn)
        err = h.loc[h.matched == 1, "time_error_sec"]
        conc, disc, tie, oc = order_consistency(h)
        mrows.append(dict(replicate=a.replicate, tool=tool, level=level, expected=len(h), tp=tp, fp=fp, fn=fn,
            precision=p if level == "strict" else None, recall=r, f1=f if level == "strict" else None,
            median_err_sec=err.median(), q1=err.quantile(.25), q3=err.quantile(.75), min_err=err.min(), max_err=err.max(),
            order_concordant=conc, order_discordant=disc, order_tied=tie, order_consistency=oc))
        for act, k in h.groupby("action_group"):
            atp, afn = int(k.tp.sum()), int(k.fn.sum()); ae = k.loc[k.matched == 1, "time_error_sec"]
            arows.append(dict(replicate=a.replicate, tool=tool, level=level, action=act, expected_count=len(k),
                tp=atp, fn=afn, recall=atp / len(k), median_time_error=ae.median()))
pd.DataFrame(mrows).to_csv(f"{a.outdir}/metrics.csv", index=False)
pd.DataFrame(arows).to_csv(f"{a.outdir}/metrics_per_action.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(pd.DataFrame(mrows).round(3).to_string(index=False)); print()
print(pd.DataFrame(arows).pivot_table(index="action", columns=["tool", "level"], values="tp").to_string())
print("\nFP (strict):", fp_by_tool, "| unmatched mappable:", len(unm))
