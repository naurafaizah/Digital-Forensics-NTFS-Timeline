#!/usr/bin/env python3
"""
DF03 - Langkah 4.2 & 4.3: normalisasi timestamp Autopsy + TSK (mactime) ke UTC.

Jalankan dari ROOT proyek (folder yang berisi 00_README ... 09_REPORT):
    python3 07_ANALYSIS/normalize_timestamps.py

Input  : 06_RAW_RESULTS/autopsy_timeline.csv   (tidak diubah)
         05_TSK_OUTPUT/mactime_timeline.csv    (tidak diubah)
         05_TSK_OUTPUT/bodyfile.txt            (hanya untuk cross-check epoch)
Output : 07_ANALYSIS/normalized_events.csv
"""
import io
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
AUTOPSY_CSV = ROOT / "06_RAW_RESULTS" / "autopsy_timeline.csv"
MACTIME_CSV = ROOT / "05_TSK_OUTPUT" / "mactime_timeline.csv"
BODYFILE = ROOT / "05_TSK_OUTPUT" / "bodyfile.txt"
OUT_FILE = ROOT / "07_ANALYSIS" / "normalized_events.csv"

# Isi nama + versi dari 00_README/tool_versions.txt
TOOL_AUTOPSY = "Autopsy 4.23.1 Timeline"
TOOL_TSK = "TSK 4.12.1 fls+mactime"

# Timezone untuk timestamp mactime yang TIDAK membawa offset.
# Ini ASUMSI -> divalidasi otomatis oleh cross-check epoch di bawah.
MACTIME_ASSUMED_TZ = "UTC"

# Pemetaan jenis timestamp -> kandidat aksi (hanya KANDIDAT; keputusan akhir di Langkah 5)
CODE_TO_ACTION = {
    "b": "create_candidate",       # Created / born ($SI/$FN crtime)
    "m": "modify_candidate",       # Modified (content)
    "a": "access_only",            # Accessed (bukan aksi user secara langsung)
    "c": "mft_change_candidate",   # MFT Changed (rename/move/delete/attr change)
}
EPOCH = pd.Timestamp("1970-01-01", tz="UTC")


def to_epoch(ts: pd.Series) -> pd.Series:
    return (ts - EPOCH).dt.total_seconds().round().astype("Int64")


def fmt_utc(ts: pd.Series) -> pd.Series:
    return ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ").fillna("")


def autopsy_code(event_type: str) -> str:
    t = event_type.lower()
    for key, code in (("creat", "b"), ("access", "a"), ("chang", "c"), ("modif", "m")):
        if key in t:
            return code
    return ""


def clean_path(p: str) -> str:
    return re.sub(r"^/img_[^/]+", "", p.strip()) or "/"


# --------------------------------------------------------------------------- Autopsy
def load_autopsy() -> pd.DataFrame:
    lines = AUTOPSY_CSV.read_text(encoding="utf-8-sig").splitlines()
    start = next(i for i, l in enumerate(lines) if "event_source" in l)  # lewati baris sampah
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), dtype=str, keep_default_na=False)
    df = df.loc[:, [c for c in df.columns if c.strip() and not c.startswith("Unnamed")]]
    df.columns = [c.strip() for c in df.columns]
    df = df[df["timestamp"].str.strip() != ""].reset_index(drop=True)

    raw = df["timestamp"].str.strip()
    tz_orig = raw.str.extract(r"(Z|[+-]\d{2}:?\d{2})$")[0].fillna("NONE")
    ts = pd.to_datetime(raw, utc=True, errors="coerce")
    ts[tz_orig == "NONE"] = pd.NaT  # jangan menebak timezone secara diam-diam

    notes = []
    for i in range(len(df)):
        n = [f"meta={df.loc[i, 'metadata_address']}", f"code={autopsy_code(df.loc[i, 'event_type'])}"]
        if tz_orig[i] == "NONE":
            n.append("NO_TZ_IN_SOURCE_NOT_CONVERTED")
        elif pd.isna(ts[i]):
            n.append("PARSE_FAILED")
        notes.append("; ".join(n))

    return pd.DataFrame({
        "tool": TOOL_AUTOPSY,
        "event_id": [f"AUT-{i + 1:04d}" for i in range(len(df))],
        "event_type": df["event_type"],
        "path": df["path"].map(clean_path),
        "timestamp_original": raw,
        "timezone_original": tz_orig,
        "timestamp_utc": fmt_utc(ts),
        "action_candidate": [CODE_TO_ACTION.get(autopsy_code(t), "unmapped") for t in df["event_type"]],
        "notes": notes,
        "_epoch": to_epoch(ts),
    })


# --------------------------------------------------------------------------- TSK
def load_mactime() -> pd.DataFrame:
    df = pd.read_csv(MACTIME_CSV, dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    need = {"Date", "Type", "Meta", "File Name"}
    if not need <= set(df.columns):
        sys.exit(f"Kolom mactime tidak sesuai. Ditemukan: {list(df.columns)}")
    df["Date"] = df["Date"].replace("", pd.NA).ffill()
    df = df.dropna(subset=["Date"]).reset_index(drop=True)

    ts = pd.to_datetime(df["Date"], errors="coerce")
    if ts.dt.tz is None:
        ts = ts.dt.tz_localize(MACTIME_ASSUMED_TZ, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
        tz_label = f"assumed:{MACTIME_ASSUMED_TZ}"
    else:
        ts = ts.dt.tz_convert("UTC")
        tz_label = "from_string"

    recs = []
    for i, r in df.iterrows():
        name = r["File Name"]
        flags = []
        if re.search(r"\(deleted(-realloc)?\)\s*$", name):
            flags.append("deleted=1")
            name = re.sub(r"\s*\(deleted(-realloc)?\)\s*$", "", name)
        if name.endswith("($FILE_NAME)"):
            flags.append("attr=FILE_NAME")
            name = name[: -len("($FILE_NAME)")].rstrip()
        for code in [c for c in r["Type"] if c in "macb"]:  # satu baris per jenis timestamp
            recs.append({
                "tool": TOOL_TSK,
                "event_type": {"m": "Modified", "a": "Accessed", "c": "Changed", "b": "Created"}[code],
                "path": name,
                "timestamp_original": r["Date"],
                "timezone_original": tz_label,
                "timestamp_utc": ts[i],
                "action_candidate": CODE_TO_ACTION[code],
                "notes": "; ".join([f"meta={r['Meta']}", f"code={code}"] + flags),
            })
    out = pd.DataFrame(recs)
    out["_epoch"] = to_epoch(out["timestamp_utc"])
    out["timestamp_utc"] = fmt_utc(out["timestamp_utc"])
    out.insert(1, "event_id", [f"TSK-{i + 1:04d}" for i in range(len(out))])
    return out


# --------------------------------------------------------------------------- cross-check
def bodyfile_epochs() -> set:
    body = pd.read_csv(BODYFILE, sep="|", header=None, dtype=str, usecols=[7, 8, 9, 10],
                       on_bad_lines="skip", engine="python")
    vals = pd.to_numeric(body.stack(), errors="coerce").dropna().astype(int)
    return set(vals[vals > 0])


def check(df: pd.DataFrame, label: str, epochs: set) -> None:
    d = df.dropna(subset=["_epoch"])
    rate = d["_epoch"].astype(int).isin(epochs).mean() if len(d) else float("nan")
    print(f"[CHECK] {label}: {len(d)}/{len(df)} baris ter-parse; "
          f"epoch cocok dengan bodyfile = {rate:.1%}")
    if rate < 1:
        print(f"        !! Tidak 100% -> periksa asumsi timezone / filter / versi bodyfile ({label}).")


def main() -> None:
    for p in (AUTOPSY_CSV, MACTIME_CSV, BODYFILE):
        if not p.exists():
            sys.exit(f"File tidak ditemukan: {p}")
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    aut, tsk = load_autopsy(), load_mactime()
    epochs = bodyfile_epochs()
    check(aut, "Autopsy", epochs)
    check(tsk, "mactime", epochs)

    cols = ["tool", "event_id", "event_type", "path", "timestamp_original",
            "timezone_original", "timestamp_utc", "action_candidate", "notes"]
    allv = pd.concat([aut, tsk], ignore_index=True)
    allv = allv.sort_values(["timestamp_utc", "tool", "event_id"]).reset_index(drop=True)
    allv[cols].to_csv(OUT_FILE, index=False)

    print(f"\nDitulis: {OUT_FILE}  ({len(allv)} baris)")
    print(allv.groupby(["tool", "timezone_original"]).size().to_string())
    print("\nBaris bermasalah (timestamp_utc kosong):", int((allv["timestamp_utc"] == "").sum()))


if __name__ == "__main__":
    main()