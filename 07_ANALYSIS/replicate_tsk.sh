#!/usr/bin/env bash
# replicate_tsk.sh - 3 replikasi TSK fls+mactime untuk DF03
# Aturan: run yang gagal TIDAK dihapus; folder run yang sudah ada TIDAK ditimpa.
export LC_ALL=C
ROOT=/mnt/c/Users/Advan/Documents/DF03_NFTs
cd "$ROOT" || exit 1

IMG=03_WORKING_COPY/DF03_working.dd
BASE=$(ls 01_BASELINE/* | head -n1)
OFFSET=""                       # isi mis. 2048 jika mmls menunjukkan partisi NTFS; kosongkan jika tidak dipakai
OUT=05_TSK_OUTPUT/replicates
LOG=06_RAW_RESULTS/tsk_runs_log.csv
TOOL="TSK 4.12.1 fls+mactime"

OFFSET_ARG=""
[ -n "$OFFSET" ] && OFFSET_ARG="-o $OFFSET"

mkdir -p "$OUT" 06_RAW_RESULTS
if [ ! -f "$LOG" ]; then
  echo "case_id,tool,replicate,start_utc,image_hash_ok,fls_sec,mactime_sec,total_sec,fls_rc,mactime_rc,bodyfile_lines,bodyfile_sha256,csv_sha256,identical_to_R1,status" > "$LOG"
fi

for R in 1 2 3; do
  CASE="DF03-TSK-01-R${R}"
  D="$OUT/R${R}"
  if [ -e "$D" ]; then echo "SKIP R${R}: $D sudah ada (tidak ditimpa)"; continue; fi
  mkdir -p "$D"

  # verifikasi hash working copy == baseline sebelum tiap run
  H_IMG=$(sha256sum "$IMG" | cut -d' ' -f1)
  H_BASE=$(sha256sum "$BASE" | cut -d' ' -f1)
  [ "$H_IMG" = "$H_BASE" ] && HASH_OK=YES || HASH_OK=NO

  START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  t0=$EPOCHREALTIME
  fls -r -m / $OFFSET_ARG "$IMG" > "$D/bodyfile.txt" 2> "$D/fls_stderr.txt"
  RC1=$?
  t1=$EPOCHREALTIME
  mactime -d -y -b "$D/bodyfile.txt" > "$D/mactime_timeline.csv" 2> "$D/mactime_stderr.txt"
  RC2=$?
  t2=$EPOCHREALTIME

  T_FLS=$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.3f", b-a}')
  T_MAC=$(awk -v a="$t1" -v b="$t2" 'BEGIN{printf "%.3f", b-a}')
  T_TOT=$(awk -v a="$t0" -v b="$t2" 'BEGIN{printf "%.3f", b-a}')

  LINES=$(wc -l < "$D/bodyfile.txt")
  H_BODY=$(sha256sum "$D/bodyfile.txt" | cut -d' ' -f1)
  H_CSV=$(sha256sum "$D/mactime_timeline.csv" | cut -d' ' -f1)

  if [ "$R" = "1" ]; then
    R1_BODY=$H_BODY; R1_CSV=$H_CSV; IDENT="baseline_R1"
  else
    if [ "$H_BODY" = "$R1_BODY" ] && [ "$H_CSV" = "$R1_CSV" ]; then IDENT=YES; else IDENT=NO; fi
  fi

  STATUS=OK
  { [ "$RC1" -ne 0 ] || [ "$RC2" -ne 0 ] || [ "$LINES" -eq 0 ] || [ "$HASH_OK" = "NO" ]; } && STATUS=FAILED_KEEP_LOG

  echo "$CASE,$TOOL,R${R},$START,$HASH_OK,$T_FLS,$T_MAC,$T_TOT,$RC1,$RC2,$LINES,$H_BODY,$H_CSV,$IDENT,$STATUS" >> "$LOG"
  echo "R${R}: $STATUS | total ${T_TOT}s | bodyfile ${LINES} baris | identik_dgn_R1=$IDENT"
done

echo "--- pembanding dengan run pilot lama (tidak diubah) ---"
sha256sum 05_TSK_OUTPUT/bodyfile.txt 05_TSK_OUTPUT/mactime_timeline.csv 2>/dev/null
