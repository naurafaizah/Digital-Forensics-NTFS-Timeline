"""Diagnostik COPY - cocokkan event COPY dari mactime_diag.csv (fls per-inode).
Jalankan dari 07_ANALYSIS:
    python3 step7b_diag_copy.py ../05_TSK_OUTPUT/mactime_diag.csv ../02_GROUND_TRUTH/expected_event.csv
Output: diag_copy_match.csv  (TERPISAH dari event_match.csv utama)

SESUAIKAN dengan event_matching_rule.txt kamu:
  WINDOW_SEC       = toleransi waktu (detik)
  REQUIRED_TYPE    = huruf mactime yang dianggap bukti COPY ('b' = Created)
"""
import sys
import pandas as pd

WINDOW_SEC = 2
REQUIRED_TYPE = "b"
TOOL = "TSK 4.12.1 fls per-inode (diagnostik)"
TYPE_NAME = {"m": "Modified", "a": "Accessed", "c": "Changed", "b": "Created"}

mac = pd.read_csv(sys.argv[1])
exp = pd.read_csv(sys.argv[2], encoding="utf-8-sig")
mac["time"] = pd.to_datetime(mac["Date"], utc=True)
mac["path"] = mac["File Name"].str.replace(r" \(\$FILE_NAME\)$", "", regex=True) \
                              .str.replace(r" \(deleted.*\)$", "", regex=True)

rows = []
for _, e in exp[exp.event_type == "COPY"].iterrows():
    et = pd.to_datetime(e.event_time_utc, utc=True)
    cand = mac[(mac.path == e.destination_path)
               & mac.Type.str.contains(REQUIRED_TYPE)
               & ((mac.time - et).abs().dt.total_seconds() <= WINDOW_SEC)].copy()
    cand["err"] = (cand.time - et).abs().dt.total_seconds()
    cand = cand.sort_values(["err", "Meta"])      # err terkecil, lalu urut Meta
    if len(cand):
        b = cand.iloc[0]
        rows.append(dict(expected_event_id=e.event_id, expected_action="COPY",
            expected_path=e.destination_path, expected_time=e.event_time_utc, tool=TOOL,
            matched=1, matched_event_type=TYPE_NAME[REQUIRED_TYPE], matched_path=b.path,
            matched_time=b.time.strftime("%Y-%m-%dT%H:%M:%SZ"), time_error_sec=b.err,
            classification="TP", notes=f"{len(cand)} kandidat; meta={b.Meta}; run diagnostik setelah melihat hasil utama",
            action_group="COPY", rule="diag"))
    else:
        rows.append(dict(expected_event_id=e.event_id, expected_action="COPY",
            expected_path=e.destination_path, expected_time=e.event_time_utc, tool=TOOL,
            matched=0, classification="FN", notes="tidak ada kandidat dalam window",
            action_group="COPY", rule="diag"))
out = pd.DataFrame(rows)
out.to_csv("diag_copy_match.csv", index=False)
tp = int((out.classification == "TP").sum())
print(out[["expected_event_id", "matched_path", "time_error_sec", "classification"]].to_string(index=False))
print(f"COPY: TP={tp} FN={len(out)-tp} Recall={tp/len(out):.3f}")
