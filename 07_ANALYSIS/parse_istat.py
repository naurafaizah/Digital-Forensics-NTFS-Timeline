#!/usr/bin/env python3
"""
DF03 - Metode PELENGKAP: parsing raw output istat (05_TSK_OUTPUT/istat_raw/inode_N.txt)
ke skema normalized_events (9 kolom), terpisah dari jalur utama fls+mactime.

Jalankan dari root proyek:
    python3 07_ANALYSIS/parse_istat.py
Output: 07_ANALYSIS/normalized_events_istat.csv  (file normalized_events.csv TIDAK diubah)
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
RAW_DIR = ROOT / "05_TSK_OUTPUT" / "istat_raw"
BODYFILE = ROOT / "05_TSK_OUTPUT" / "bodyfile.txt"
OUT_FILE = ROOT / "07_ANALYSIS" / "normalized_events_istat.csv"

TOOL_ISTAT = "TSK 4.12.1 istat (pelengkap)"
TZ_LABELS = {"UTC": "UTC", "GMT": "UTC", "WIB": "Asia/Jakarta"}  # label di output istat -> zona
FIELD_TO_CODE = {"Created": "b", "File Modified": "m", "MFT Modified": "c", "Accessed": "a"}
FIELD_TO_TYPE = {"Created": "Created", "File Modified": "Modified",
                 "MFT Modified": "Changed", "Accessed": "Accessed"}
CODE_TO_ACTION = {"b": "create_candidate", "m": "modify_candidate",
                  "a": "access_only", "c": "mft_change_candidate"}
EPOCH = pd.Timestamp("1970-01-01", tz="UTC")
TIME_RE = re.compile(r"^(Created|File Modified|MFT Modified|Accessed):\s+(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+\((\w+)\)")


def parse_one(path: Path):
    inode, alloc, section, name, parent = None, "", None, "", ""
    times = {"SI": {}, "FN": {}}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith("Entry:"):
            inode = s.split()[1]
        elif s in ("Allocated File", "Allocated Directory"):
            alloc = "1"
        elif s in ("Not Allocated File", "Not Allocated Directory"):
            alloc = "0"
        elif s.startswith("$STANDARD_INFORMATION Attribute Values"):
            section = "SI"
        elif s.startswith("$FILE_NAME Attribute Values"):
            section = "FN"
        elif s.startswith("Attributes:"):
            section = None
        elif section == "FN" and s.startswith("Name:"):
            name = s[len("Name:"):].strip()
        elif section == "FN" and s.startswith("Parent MFT Entry:"):
            parent = s.split()[3]
        elif section:
            m = TIME_RE.match(s)
            if m:
                times[section][m.group(1)] = (m.group(2), m.group(3))
    return inode, alloc, name, parent, times


def main():
    files = sorted(RAW_DIR.glob("inode_*.txt"), key=lambda p: int(re.findall(r"\d+", p.stem)[0]))
    if not files:
        sys.exit(f"Tidak ada file di {RAW_DIR}")
    recs, skipped = [], []
    for f in files:
        inode, alloc, name, parent, times = parse_one(f)
        if not inode or not name or not (times["SI"] or times["FN"]):
            skipped.append(f.name)  # entri kosong/tak terpakai; dicatat, tidak dibuang diam-diam
            continue
        for attr, d in times.items():
            for field, (raw, label) in d.items():
                code = FIELD_TO_CODE[field]
                tz = TZ_LABELS.get(label)
                ts = pd.NaT
                if tz:
                    ts = pd.to_datetime(raw, errors="coerce")
                    if pd.notna(ts):
                        ts = ts.tz_localize(tz).tz_convert("UTC")
                note = [f"meta={inode}", f"attr={attr}", f"code={code}", f"alloc={alloc}", f"parent={parent}"]
                if pd.isna(ts):
                    note.append("TZ_LABEL_UNKNOWN_OR_PARSE_FAILED")
                recs.append({"tool": TOOL_ISTAT, "event_type": FIELD_TO_TYPE[field], "path": name,
                             "timestamp_original": raw, "timezone_original": label,
                             "timestamp_utc": ts, "action_candidate": CODE_TO_ACTION[code],
                             "notes": "; ".join(note), "_inode": inode})
    df = pd.DataFrame(recs)
    df["_epoch"] = ((df["timestamp_utc"] - EPOCH).dt.total_seconds().round()).astype("Int64")
    df["timestamp_utc"] = df["timestamp_utc"].dt.strftime("%Y-%m-%dT%H:%M:%SZ").fillna("")
    df.insert(1, "event_id", [f"IST-{i + 1:04d}" for i in range(len(df))])

    # cross-check per inode terhadap bodyfile (hanya inode yang ada di bodyfile)
    body = pd.read_csv(BODYFILE, sep="|", header=None, dtype=str, usecols=[2, 7, 8, 9, 10],
                       on_bad_lines="skip", engine="python")
    body["inode"] = body[2].str.split("-").str[0]
    ep = {}
    for _, r in body.iterrows():
        for c in (7, 8, 9, 10):
            v = pd.to_numeric(r[c], errors="coerce")
            if pd.notna(v) and v > 0:
                ep.setdefault(r["inode"], set()).add(int(v))
    sub = df[df["_inode"].isin(ep) & df["_epoch"].notna()]
    ok = sum(int(e) in ep[i] for i, e in zip(sub["_inode"], sub["_epoch"]))
    print(f"[CHECK] istat vs bodyfile (per inode, {sub['_inode'].nunique()} inode yang ada di bodyfile): "
          f"{ok}/{len(sub)} cocok")
    print(f"Inode di istat tapi TIDAK di bodyfile: {sorted(set(df['_inode']) - set(ep), key=int)}")
    print(f"Entri dilewati (kosong/tak bernama): {len(skipped)} -> {skipped[:8]}{'...' if len(skipped) > 8 else ''}")

    cols = ["tool", "event_id", "event_type", "path", "timestamp_original",
            "timezone_original", "timestamp_utc", "action_candidate", "notes"]
    df[cols].to_csv(OUT_FILE, index=False)
    print(f"Ditulis: {OUT_FILE} ({len(df)} baris)")


if __name__ == "__main__":
    main()
