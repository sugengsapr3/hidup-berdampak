# Format standar CBT HTML — HIDUP BERDAMPAK

Status: **rancangan integrasi, belum aktif**.

## Aturan penting

- File HTML lama tetap dapat diunggah dan dijalankan, tetapi nilainya belum otomatis masuk Parent Dashboard.
- Untuk file CBT baru, ChatGPT harus menghasilkan 1 file HTML lengkap dengan soal, navigasi, timer, dan kemampuan menghitung jawaban.
- Kunci jawaban harus diproses dan divalidasi oleh server sebelum nilai disimpan; server tidak boleh menerima begitu saja angka nilai dari HTML.
- HTML yang diunggah berjalan terisolasi; jangan mengizinkan akses langsung ke session Admin atau rahasia API.
- Setiap pengerjaan mempunyai `attempt_id` UUID yang stabil agar penyimpanan ulang tidak menyebabkan nilai ganda.
- Sesudah soal selesai, browser mengirim pilihan jawaban A–E dan attempt ID; server menghitung nilai dan mencatatnya ke `learning_results`.
- Untuk HTML yang belum mengikuti format standar, sistem harus menampilkan peringatan bahwa nilai belum terintegrasi.

## Tahapan peluncuran

1. Tetapkan manifest metadata dan kunci jawaban di database saat upload.
2. Tambahkan jembatan komunikasi aman antara HTML terisolasi dan API penilaian.
3. Pastikan hasil masuk Neon Preview dan terlihat di Parent Dashboard Preview.
4. Baru buat pull request ke `main`, setelah pengujian dan pemeriksaan keamanan.

Jangan klaim nilai CBT HTML baru sudah otomatis tersimpan sebelum langkah 1–3 selesai dan diuji.


## Metadata analitik (opsional)
- `subject`: satu mata pelajaran, atau mata pelajaran dan bab eksplisit, misalnya `Matematika - SPLDV`.
- `question_subjects`: daftar mata pelajaran untuk tiap nomor, jumlah sama dengan `answer_keys`. Gunakan label yang tersedia di Learning Hub (misalnya Matematika, IPA, Bahasa Inggris).
- `question_levels`: daftar Mudah, Sedang, atau Sulit untuk tiap nomor, jumlah sama dengan `answer_keys`.
- Rincian dihitung oleh server dari jawaban aktual pada pengiriman berikutnya; riwayat yang hanya memiliki nilai total tidak dipecah secara retrospektif.
- Dashboard memakai hasil terakhir per judul paket dan subject; pembobot nilai mapel berdasarkan jumlah soal. Target internal 75/100; progres = persentase mapel yang terukur dan memenuhi target, bukan penyelesaian kurikulum. Hasil paket campuran tanpa rincian tidak dihitung sebagai nilai masing-masing mapel.

- `Bahasa Arab` diterima sebagai label `question_subjects`. Paket gabungan Trensains dapat menggunakan `subject: "Matematika, IPA, Bahasa Arab"` dan label sah untuk setiap nomor sehingga nilai total dan ketiga mapel dihitung server.
- Tombol migrasi lama hanya muncul untuk HTML Ibad Arrahman dengan sidik jari dan titik patch terverifikasi; file baru tanpa manifest tetap tidak terintegrasi.
