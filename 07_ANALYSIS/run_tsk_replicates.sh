#!/bin/bash
# Jalankan di WSL dari C:\DF03_NFTs -> cd /mnt/c/DF03_NFTs ; bash run_tsk_replicates.sh [OFFSET_SEKTOR]
# Image working TIDAK diubah. Setiap run disimpan terpisah (R1,R2,R3); failed run jangan dihapus.
IMG=03_WORKING_COPY/DF03_working.dd
OFF=${1:-}            # kosongkan bila fls membaca image langsung (sesuai mmls.txt)
OUT=05_TSK_OUTPUT; LOG=06_RAW_RESULTS/runtime_log.csv
[ -f $LOG ] || echo "case_id,tool,replicate,runtime_sec,rows_bodyfile,sha256_bodyfile,sha256_mactime,status" > $LOG
sha256sum $IMG | tee -a 02_GROUND_TRUTH/working_hash_before_replicates.txt
for R in R1 R2 R3; do
  CID=DF03-TSK-01-$R
  S=$(date +%s.%N)
  if [ -n "$OFF" ]; then fls -r -m / -o $OFF $IMG > $OUT/bodyfile_$R.txt 2> $OUT/fls_stderr_$R.txt
  else fls -r -m / $IMG > $OUT/bodyfile_$R.txt 2> $OUT/fls_stderr_$R.txt; fi
  ST=$?
  mactime -d -y -b $OUT/bodyfile_$R.txt > $OUT/mactime_timeline_$R.csv 2> $OUT/mactime_stderr_$R.txt
  MST=$?
  [ $ST -eq 0 ] && [ $MST -eq 0 ] && STATUS=ok || STATUS=failed
  E_=$(date +%s.%N)
  RT=$(echo "$E_ - $S" | bc)
  echo "$CID,TSK 4.12.1 fls+mactime,$R,$RT,$(wc -l < $OUT/bodyfile_$R.txt),$(sha256sum $OUT/bodyfile_$R.txt|cut -d' ' -f1),$(sha256sum $OUT/mactime_timeline_$R.csv|cut -d' ' -f1),$STATUS" >> $LOG
done
sha256sum $IMG | tee -a 02_GROUND_TRUTH/working_hash_after_replicates.txt
cat $LOG
