#!/usr/bin/env python3
"""
DF03 - Langkah 5: matching expected event vs hasil tool (Autopsy, TSK fls+mactime, TSK istat).

Jalankan dari ROOT proyek, SETELAH 00_README/event_matching_rule.txt ditulis:
    python3 07_ANALYSIS/event_match.py

Input : 02_GROUND_TRUTH/expected_event.csv
        07_ANALYSIS/object_inode_map.csv
        07_ANALYSIS/normalized_events.csv          (Autopsy + fls/mactime)
        07_ANALYSIS/normalized_events_istat.csv    (pelengkap)
        00_README/rule_B_mapping.json              (hanya untuk Aturan B)
Output: 07_ANALYSIS/event_match.csv                (1 baris = expected event x tool x aturan)
        06_RAW_RESULTS/match_candidates.csv        (SEMUA timestamp pada inode target + selisihnya)

Aturan A (utama)  : cocok bila ada timestamp APA PUN (b/m/c/a) pada inode target dalam toleransi.
Aturan B (ketat)  : cocok bila jenis timestamp termasuk yang dipetakan di rule_B_mapping.json.
Identitas objek   : lewat inode (object_inode_map.csv); COPY memakai copy_inode.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
EXPECTED = ROOT / "02_GROUND_TRUTH" / "expected_event.csv"
OBJMAP = ROOT / "07_ANALYSIS" / "object_inode_map.csv"
NORM_FILES = [ROOT / "07_ANALYSIS" / "normalized_events.csv",
              ROOT / "07_ANALYSIS" / "normalized_events_istat.csv"]
RULE_B = ROOT / "00_README" / "rule_B_mapping.json"
OUT_MATCH = ROOT / "07_ANALYSIS" / "event_match.csv"
OUT_CAND = ROOT / "06_RAW_RESULTS" / "match_candidates.csv"

TOLERANCE_SEC = 2.0            # sesuai keputusan: +/- 2 detik
CODE_ORDER = {"b": 0, "m": 1, "c": 2, "a": 3}
ACTIONS = ["CREATE", "MODIFY", "RENAME", "COPY", "MOVE", "DELETE"]


def first_num(s: str) -> str:
    return str(s).split("-")[0].strip()


def note_get(notes: str, key: str) -> str:
    m = re.search(rf"{key}=([^;]+)", notes)
    return m.group(1).strip() if m else ""


def load_rule_b():
    if not RULE_B.exists():
        RULE_B.write_text(json.dumps({a: None for a in ACTIONS}, indent=2), encoding="utf-8")
        print(f"[INFO] Template dibuat: {RULE_B}\n       Isi dengan daftar kode timestamp, mis. "
              f'{{"CREATE": ["b"], ...}} (b=Created, m=Modified, c=MFT Changed, a=Accessed).\n'
              f"       Aturan B dilewati pada run ini.")
        return None
    m = json.loads(RULE_B.read_text(encoding="utf-8"))
    if any(not isinstance(m.get(a), list) or not m[a] for a in ACTIONS):
        print(f"[INFO] {RULE_B.name} belum lengkap (setiap aksi perlu daftar kode). Aturan B dilewati.")
        return None
    return m


def main():
    for p in [EXPECTED, OBJMAP] + NORM_FILES:
        if not p.exists():
            sys.exit(f"File tidak ditemukan: {p}")

    exp = pd.read_csv(EXPECTED, encoding="utf-8-sig", dtype=str)
    exp["t"] = pd.to_datetime(exp["event_time_utc"], utc=True)
    omap = pd.read_csv(OBJMAP, dtype=str).set_index("object_id")

    ev = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in NORM_FILES], ignore_index=True)
    ev["t"] = pd.to_datetime(ev["timestamp_utc"].replace("", pd.NA), utc=True, errors="coerce")
    ev["inode"] = ev["notes"].map(lambda n: note_get(n, "meta")).map(first_num)
    ev["code"] = ev["notes"].map(lambda n: note_get(n, "code"))
    ev["is_fn"] = ev["notes"].str.contains(r"attr=(?:FILE_NAME|FN)")
    tools = list(ev["tool"].unique())

    rule_b = load_rule_b()
    rules = [("A", None)] + ([("B", rule_b)] if rule_b else [])

    match_rows, cand_rows = [], []
    for _, e in exp.iterrows():
        om = omap.loc[e["object_id"]]
        if e["event_type"] == "COPY":
            cv = om.get("copy_inode", "")
            target = first_num(cv) if isinstance(cv, str) and cv.strip() else None
        else:
            target = first_num(om["inode"])
        exp_path = e["source_path"] if e["event_type"] == "DELETE" else e["destination_path"]
        for tool in tools:
            if target is None:
                sub = ev[ev["tool"] == tool].iloc[0:0].copy()
            else:
                sub = ev[(ev["tool"] == tool) & (ev["inode"] == target) & ev["t"].notna()].copy()
            sub["err"] = (sub["t"] - e["t"]).abs().dt.total_seconds()
            sub["in_window"] = sub["err"] <= TOLERANCE_SEC
            for _, c in sub.iterrows():
                cand_rows.append({"expected_event_id": e["event_id"], "expected_action": e["event_type"],
                                  "tool": tool, "inode": target, "code": c["code"], "event_type": c["event_type"],
                                  "path": c["path"], "time_utc": c["timestamp_utc"],
                                  "time_error_sec": c["err"], "in_window": int(c["in_window"]),
                                  "notes": c["notes"]})
            for rname, rmap in rules:
                pool = sub[sub["in_window"]]
                if rmap is not None:
                    pool = pool[pool["code"].isin(rmap[e["event_type"]])]
                pool = pool.assign(_o=pool["code"].map(CODE_ORDER))
                pool = pool.sort_values(["err", "is_fn", "_o"])
                if len(pool):
                    b = pool.iloc[0]
                    note = f"{len(pool)} kandidat dalam window; terpilih: err terkecil, lalu non-FN, lalu b<m<c<a"
                    match_rows.append({
                        "expected_event_id": e["event_id"], "expected_action": e["event_type"],
                        "expected_path": exp_path, "expected_time": e["event_time_utc"], "tool": tool,
                        "matched": 1, "matched_event_type": b["event_type"], "matched_path": b["path"],
                        "matched_time": b["timestamp_utc"], "time_error_sec": b["err"],
                        "classification": "TP", "notes": f"{note}; code={b['code']}; inode={target}",
                        "action_group": e["event_type"], "rule": rname})
                else:
                    match_rows.append({
                        "expected_event_id": e["event_id"], "expected_action": e["event_type"],
                        "expected_path": exp_path, "expected_time": e["event_time_utc"], "tool": tool,
                        "matched": 0, "matched_event_type": "", "matched_path": "", "matched_time": "",
                        "time_error_sec": "", "classification": "FN",
                        "notes": f"tidak ada kandidat dalam window; inode={target}; baris pada inode={len(sub)}",
                        "action_group": e["event_type"], "rule": rname})

    pd.DataFrame(match_rows).to_csv(OUT_MATCH, index=False)
    pd.DataFrame(cand_rows).to_csv(OUT_CAND, index=False)
    res = pd.DataFrame(match_rows)
    print(f"Ditulis: {OUT_MATCH} ({len(res)} baris), {OUT_CAND} ({len(cand_rows)} baris)")
    print("\nRingkasan TP per tool x aturan (dari %d expected event):" % len(exp))
    print(res.groupby(["rule", "tool"])["matched"].sum().to_string())
    print("\nTP per aksi (Aturan A):")
    print(res[res["rule"] == "A"].pivot_table(index="action_group", columns="tool",
                                               values="matched", aggfunc="sum").to_string())


if __name__ == "__main__":
    main()
