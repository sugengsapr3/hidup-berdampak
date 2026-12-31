# TKA Preparation Center V1 — HIDUP BERDAMPAK
Snapshot per 31 Desember 2026. Program keluarga, bukan materi ujian resmi. Referensi dan jadwal dapat berubah.
## Cakupan
- Hadziq, SMP: Bahasa Indonesia dan Matematika. Prioritas 29 Maret–4 April 2027.
- Fiori, SD: Bahasa Indonesia dan Matematika; target 2028 berdasarkan tingkat kelas sekarang (proyeksi).
- Dzaky, SMA: Bahasa Indonesia, Matematika, Inggris; Ekonomi dan Geografi pilihan **sementara**. Konfirmasi sesuai mapel yang dipelajari dan jurusan tujuan. Target TKA pada kelas 12, sebelum kuliah 2029 (proyeksi).
- Hazel belum masuk jenjang TKA; lanjutkan literasi/numerasi dasar.
- 9 paket latihan original: 3 × 18 SMP, 3 × 18 SD, 3 × 36 SMA = 216 soal. Tiap paket memiliki materi, label mapel/level, kunci serta pembahasan. Bukan format/jumlah soal/durasi resmi. PGK dilatih dengan jawaban berbentuk kombinasi A–E.
## Siklus 12 minggu Hadziq
| Minggu | Fokus | Evaluasi |
|---|---|---|
| 1 (1–10 Jan) | Diagnostic, jurnal error | Baseline tanpa bantuan |
| 2–3 | Bilangan, rasio, teks tersurat | Akurasi 75% |
| 4–5 | Aljabar, SPLDV, fungsi, inferensi | Latihan dan pembahasan |
| 6–7 | Geometri, skala, Pythagoras, evaluasi teks | Penguasaan per mapel |
| 8–9 | Data/peluang, soal konteks campuran | Latihan waktu |
| 10–11 | Tryout dan remedial | Target internal 85%, setiap mapel ≥75% |
| 12 (22–28 Mar) | Kesalahan berulang, review ringan | Kesiapan dan istirahat |
Contoh ritme: Senin matematika 30 menit; Selasa bahasa Indonesia 30 menit; Rabu matematika 30–45 menit; Kamis bahasa 30 menit; Jumat analisis kesalahan 20 menit; Sabtu tryout/latihan atau pembahasan bila sempat; Minggu istirahat. Sesuaikan dengan jadwal asrama dan sekolah. Ulangi soal V1 untuk memperkuat konsep, bukan untuk mengklaim hasil tes setara ujian baru.
## Fiori dan Dzaky
Fiori: 4 sesi per minggu, 20–30 menit; bergantian matematika dan bacaan. Tryout per bulan sampai kelas 6. Dzaky: 4 sesi per minggu, 30–45 menit, bergantian tiga mapel wajib dan pilihan. Jadwal harus berdampingan dengan persiapan IELTS, SAT, dan SNBP/UTBK; jangan menambah beban tanpa meninjau hasil sekolah.
## Alur website
Login admin → Learning Hub → TKA Preparation Center → pratinjau lokal → aktivasi paket privat (INSERT ON CONFLICT DO NOTHING) → CBT → verifikasi nilai server → dashboard dan status → remedial lokal soal salah. Tidak ada perubahan pada hasil lama. Aktivasi tidak memperbarui paket lama dan tidak mengaktifkan kembali paket yang sudah dinonaktifkan. Bank soal dapat dibuka tanpa database dalam mode admin.
Target internal 75 per total, mata pelajaran, dan kategori kesulitan. Ini bukan passing grade resmi. Target penguasaan menjelang ujian dapat dinaikkan menjadi 85. Skor pengulangan lokal remedial tidak mengganti skor ujian.
## UAT preview sebelum merge
1. Pastikan Preview menggunakan Neon database terpisah dari Production; jangan membuat nilai uji di database Production.
2. Login admin. Cek halaman TKA dan sembilan paket. Coba akses anonim/nonadmin (harus 403 untuk center/preview/bank dan endpoint CBT pribadi). Periksa bahwa paket TKA tidak terlihat pada halaman anak bagi pengunjung umum.
3. Aktivasi dua kali; harus tetap 9 UUID paket, tidak menimpa paket lama. Nonaktifkan paket via manager; aktivasi ulang tidak boleh membuka paket itu.
4. Mulai diagnostic Hadziq dan pastikan status Sedang dikerjakan. Jawab beberapa soal benar dan salah, kirim; pastikan server menghitung dan dashboard menampilkan nilai serta breakdown mapel/level. Uji klik ulang pada kegagalan jaringan dan tidak ada nilai ganda.
5. Buka remedial, jawab ulang soal yang salah; nilai resmi latihan jangan berubah. Uji waktu habis, navigasi, perangkat layar kecil, pratinjau tanpa simpan.
6. Uji khusus Dzaky bahwa Ekonomi dan Geografi muncul dalam rincian; coba Fiori dan regresi paket lama.
7. Merge ke main setelah UAT disetujui. Aktivasi paket di Production secara eksplisit. Ulangi smoke test tanpa data palsu.
## Batas V1 dan V2
Latihan Daily Practice adalah satu paket awal per jenjang, bukan kalender soal baru otomatis; perlu tambahan soal agar tryout berkala tidak mengulang item. Format PGK disederhanakan. Tidak menggunakan penilaian resmi/IRT. Kunci ada di HTML dan repository: latihan, bukan proctored test. Remedial lokal tidak menyimpan progres lintas perangkat. Login admin keluarga saja; belum akun anggota, akses anak terpisah, atau penagihan Family Membership Rp10.000/tahun. Sebelum akses publik, buat tenant keluarga, autentikasi anak/pembimbing, isolasi data server, entitlement berbayar, keamanan dan kebijakan privasi.
## Sumber resmi
- https://pusmendik.kemendikdasmen.go.id/tka/kerangka/sd/
- https://pusmendik.kemendikdasmen.go.id/tka/kerangka/smp/
- https://pusmendik.kemendikdasmen.go.id/tka/kerangka/sma/
- https://pusmendik.kemendikdasmen.go.id/uploads/regulasi/Kepmendikdasmen_No_56_Tahun_2026_Pedoman_TKA_AN.pdf
- https://www.kemendikdasmen.go.id/berita/16623-dari-tka-hingga-budaya-sekolah-aman-dan-nyaman-mendikdasmen-paparkan-arah-kebijakan-pendidikan
