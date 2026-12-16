# Verifikasi RENAME di GUI Autopsy (EVT-013 s.d. EVT-018)

Hipotesis (BELUM terbukti, harus dicek): TSK mencocokkan RENAME lewat timestamp "a" milik atribut $FILE_NAME (meta 20-48-1, 07:13Z), sedangkan Timeline Autopsy hanya menampilkan timestamp $STANDARD_INFORMATION (meta 20-128-2). Jadi Autopsy tidak "salah", mungkin hanya tidak menampilkan layer itu.

Langkah (ulangi minimal untuk case01 dan satu case lain, ideal ke-6):
1. Tools > Timeline > List View, zoom ke 2026-08-12 07:10-07:20Z (UTC). Filter text: `case01`. Screenshot SS-R1: tidak ada event 07:13Z.
2. Matikan semua filter selain File System lalu cari 07:13 secara manual (Event Type: File Modified/Accessed/Changed/Created). Screenshot SS-R2: hasil kosong di 07:13.
3. Tree > Data Sources > ...dd > `$OrphanFiles` > klik `case01.txt` > tab **File Metadata**. Screenshot SS-R3: cari blok `$FILE_NAME` dan baca baris Created/File Modified/MFT Modified/Accessed. Catat apakah Accessed = 07:13:00Z (cek timezone tampilan = UTC).
4. Tab **Data Artifacts/Results** dan **Other Occurrences** juga di-screenshot bila ada isi (SS-R4).
5. Bandingkan dengan CLI: `istat -o <off> 03_WORKING_COPY/DF03_working.dd 20 > 05_TSK_OUTPUT/istat_20.txt` (screenshot SS-R5, sorot $FILE_NAME 07:13).
6. Isi tabel: 
| case | Timeline Autopsy ada event 07:13? | File Metadata menampilkan $FILE_NAME a=07:13? | istat inode | Kesimpulan |
Keputusan:
- Jika File Metadata menampilkan 07:13 -> data ADA di Autopsy tetapi tidak di Timeline: penyebab = cakupan view (bukan kegagalan ekstraksi). Tulis demikian, jangan klaim tool salah.
- Jika tidak tampil -> catat apa adanya sebagai temuan, jangan diubah supaya cocok hipotesis.
Penamaan screenshot: DF03-RENAME-EVT013-SS-R1.png dst.
Peringatan interpretasi: timestamp "a" di $FILE_NAME hanya bukti tidak langsung bahwa nama berubah; itu bukan catatan rename eksplisit.
