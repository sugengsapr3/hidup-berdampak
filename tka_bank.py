"""Original, versioned TKA training bank. Not official exam items."""
import random
import uuid

PROFILES = {
    "hadziq": ("SMP", "Hadziq", "29 Maret–4 April 2027 (jadwal diumumkan)", [
        ("1–10 Januari", "Diagnostik, catat kesalahan, bilangan dan bacaan eksplisit."),
        ("11 Januari–7 Februari", "Rasio, aljabar, fungsi; simpulan dan bukti teks."),
        ("8 Februari–7 Maret", "Geometri, peluang, evaluasi teks; latihan 30–45 menit, 5 hari/minggu."),
        ("8–21 Maret", "Tryout mingguan, remedial per topik, periksa strategi waktu."),
        ("22–28 Maret", "Review ringan, tidur cukup, cek petunjuk sekolah.")]),
    "fiori": ("SD", "Fiori", "Target kelas 6 / 2028 (proyeksi)", [
        ("Jan–Mar 2027", "Diagnostik; pecahan, operasi, bacaan informasi dan cerita."),
        ("Apr–Jun 2027", "Geometri, pengukuran, tabel dan diagram; simpulan bacaan."),
        ("Jul–Des 2027", "Soal cerita multilangkah dan evaluasi isi teks; 20–30 menit, 4 hari/minggu."),
        ("Jan–TKA 2028", "Tryout berkala dan remedial; ikuti kalender resmi.")]),
    "dzaky": ("SMA", "Dzaky", "Target kelas 12 / sebelum kuliah 2029 (proyeksi)", [
        ("Jan–Jun 2027", "Diagnostik dasar matematika, literasi Indonesia/Inggris; pengantar ekonomi/geografi."),
        ("Jul 2027–Jun 2028", "Fungsi, geometri, data, trigonometri; analisis teks dan mapel pilihan."),
        ("Jul 2028–TKA", "Tryout berkala, remedial; konfirmasi dua mapel pilihan dengan sekolah."),
        ("Selepas TKA", "Lanjutkan persiapan SNBP/UTBK, IELTS dan SAT sesuai tujuan studi.")]),
}
MODES = ("Diagnostic", "Daily Practice", "Tryout")
SOURCES = [
    ("Kerangka SD", "https://pusmendik.kemendikdasmen.go.id/tka/kerangka/sd/"),
    ("Kerangka SMP", "https://pusmendik.kemendikdasmen.go.id/tka/kerangka/smp/"),
    ("Kerangka SMA", "https://pusmendik.kemendikdasmen.go.id/tka/kerangka/sma/"),
    ("Pedoman TKA/AN 2026", "https://pusmendik.kemendikdasmen.go.id/uploads/regulasi/Kepmendikdasmen_No_56_Tahun_2026_Pedoman_TKA_AN.pdf"),
    ("Jadwal 2027", "https://www.kemendikdasmen.go.id/berita/16623-dari-tka-hingga-budaya-sekolah-aman-dan-nyaman-mendikdasmen-paparkan-arah-kebijakan-pendidikan"),
]
SCOPE = {
    "SD": {"Bahasa Indonesia": "Teks informasi/fiksi: pemahaman tersurat, inferensi, evaluasi dan apresiasi.", "Matematika": "Bilangan; geometri dan pengukuran; data."},
    "SMP": {"Bahasa Indonesia": "Teks informasi/fiksi: pemahaman, inferensi, evaluasi dan apresiasi.", "Matematika": "Bilangan; aljabar; geometri dan pengukuran; data dan peluang."},
    "SMA": {"Bahasa Indonesia": "Pemahaman tekstual, inferensial, evaluasi dan apresiasi.", "Matematika": "Bilangan; aljabar; geometri dan pengukuran; data dan peluang; trigonometri.", "Bahasa Inggris": "Reading comprehension: explicit information, inference, evaluation.", "Ekonomi": "Konsep dasar; mikro dan makro; ekonomi internasional; akuntansi dasar.", "Geografi": "Wilayah; proses fisik/sosial; interaksi manusia-lingkungan; mitigasi; penerapan geografi."},
}

# Every source text is fictional/original. Answer followed by three distractors.
# Topic | difficulty | prompt | correct | distractors | explanation
READING = {
("SD",0): ("""Taman Baca Melati dibuka setiap Sabtu. Pada minggu pertama, pengurus mencatat 18 pengunjung. Dua minggu kemudian, jumlahnya mencapai 31. Sinta mengusulkan pojok cerita agar anak-anak yang belum lancar membaca dapat ikut menikmati buku. Pengurus kemudian mengajak siswa yang lebih besar membacakan cerita. Beberapa anak kembali pada Sabtu berikutnya dan membawa teman. Meski demikian, jumlah pengunjung belum cukup untuk menentukan apakah semua anak sudah lebih lancar membaca.""", """
Informasi tersurat|Mudah|Kapan taman baca dibuka?|Setiap Sabtu|Setiap Jumat|Setiap hari|Setiap Minggu|Kalimat pertama menyebut Sabtu.
Informasi tersurat|Mudah|Berapa pengunjung pada minggu pertama?|18|31|13|49|Teks menyebut angka awal 18.
Inferensi|Sedang|Mengapa Sinta mengusulkan pojok cerita?|Agar anak yang belum lancar membaca dapat menikmati buku|Agar taman baca tutup|Agar jumlah buku berkurang|Agar siswa besar berhenti membaca|Usulan tersebut menjembatani kemampuan membaca yang berbeda.
Ide pokok|Sedang|Gagasan utama teks adalah ...|Upaya taman baca membuat kegiatan membaca lebih mudah diikuti|Cara membeli buku mahal|Persaingan antar taman baca|Jadwal libur sekolah|Kegiatan, usulan, dan hasil awal semuanya berkaitan dengan akses membaca.
Evaluasi|Sulit|Data tambahan apa yang tepat untuk menilai peningkatan kemampuan membaca?|Hasil membaca anak sebelum dan sesudah program|Warna dinding taman|Jumlah kursi saja|Nama semua teman pengurus|Perubahan kemampuan perlu diukur secara langsung pada dua waktu.
Evaluasi|Sulit|Pernyataan mana yang didukung sekaligus terbatas oleh data?|Kunjungan meningkat, tetapi kemampuan membaca belum terbukti meningkat|Semua anak sudah lancar|Program gagal karena tidak ada buku|Kunjungan justru menurun|Jumlah kunjungan dan kemampuan membaca adalah dua ukuran berbeda.
"""),
("SD",1): ("""Raka memelihara dua tanaman cabai. Ia meletakkan tanaman A di dekat jendela dan B di sudut kamar. Keduanya disiram dengan jumlah air yang sama. Setelah dua minggu, daun tanaman A lebih hijau. Raka ingin segera menyimpulkan bahwa cahaya matahari adalah satu-satunya penyebab. Kakaknya mengingatkan bahwa jenis tanah kedua pot ternyata berbeda. Raka pun menyiapkan percobaan baru dengan tanah yang sama.""", """
Informasi tersurat|Mudah|Di mana tanaman A diletakkan?|Dekat jendela|Sudut kamar|Di dapur|Di gudang|Lokasi A dinyatakan langsung.
Informasi tersurat|Mudah|Apa yang dibuat sama pada percobaan pertama?|Jumlah air|Jenis tanah|Tempat pot|Warna daun|Kedua pot disiram dengan air sama banyak.
Inferensi|Sedang|Mengapa Raka menyiapkan percobaan baru?|Agar pengaruh cahaya lebih mudah dibedakan dari pengaruh tanah|Agar B tidak memiliki daun|Agar tidak perlu menyiram|Agar semua pot berada di sudut|Jenis tanah berbeda dapat ikut memengaruhi hasil.
Makna kata|Sedang|Makna menyimpulkan dalam bacaan adalah ...|Menarik pendapat berdasarkan informasi|Menanam benih|Mengulang kalimat tanpa memahami|Menghapus catatan|Raka hendak menarik hasil dari pengamatan.
Evaluasi|Sulit|Manakah rancangan percobaan yang lebih adil?|Tanah dan air sama, cahaya berbeda|Tanah, air, dan cahaya semuanya berbeda|Hanya mengamati A|Menyiram B dua kali lebih banyak|Faktor lain dibuat sama agar perbedaan cahaya dapat diuji.
Apresiasi|Sulit|Sikap baik yang ditunjukkan Raka setelah diingatkan adalah ...|Bersedia memperbaiki percobaan|Menolak semua masukan|Menyembunyikan hasil|Mengubah catatan agar sesuai dugaan|Ia menyiapkan percobaan baru, bukan mempertahankan kesimpulan tergesa-gesa.
"""),
("SD",2): ("""Hujan deras membuat jalan menuju jembatan kecil licin. Nur melihat seorang nenek kesulitan membawa keranjang. Ia menawarkan bantuan, tetapi melihat air sungai mulai naik. Nur mengajak nenek menunggu di warung yang lebih tinggi, lalu meminta penjaga warung menghubungi keluarga nenek. Saat hujan reda, mereka pulang lewat jalan lain yang aman. Nur terlambat tiba di rumah, tetapi ia menjelaskan sebabnya kepada ibu.""", """
Urutan peristiwa|Mudah|Apa yang dilakukan Nur setelah melihat sungai naik?|Mengajak nenek menunggu di warung|Menyebrangi jembatan berlari|Membuang keranjang|Pulang sendirian|Tindakan ini disebut setelah pengamatan sungai.
Informasi tersurat|Mudah|Siapa yang diminta menghubungi keluarga nenek?|Penjaga warung|Ibu Nur|Petugas sekolah|Sopir bus|Nur meminta bantuan penjaga warung.
Inferensi|Sedang|Mengapa Nur memilih warung yang lebih tinggi?|Menghindari risiko air sungai yang naik|Untuk berbelanja lama|Karena tidak mau menolong|Untuk melihat hujan dari jembatan|Lokasi tinggi dipilih sebagai tempat menunggu lebih aman.
Watak tokoh|Sedang|Dua watak Nur yang tampak paling kuat adalah ...|Peduli dan berhati-hati|Pemarah dan ceroboh|Sombong dan malas|Penakut dan tidak jujur|Ia menolong sambil mempertimbangkan keselamatan.
Apresiasi|Sulit|Amanat yang paling sesuai adalah ...|Menolong orang lain perlu disertai pertimbangan keselamatan|Selalu menyeberang meski sungai naik|Keterlambatan harus disembunyikan|Jangan meminta bantuan siapa pun|Nur memilih bantuan yang tidak mempertaruhkan keselamatan.
Evaluasi|Sulit|Bukti bahwa Nur bertanggung jawab kepada ibu adalah ...|Ia menjelaskan alasan keterlambatannya|Ia membawa keranjang|Ia melihat hujan|Ia tiba di warung|Penjelasan kepada ibu menunjukkan tanggung jawab atas keterlambatannya.
"""),
("SMP",0): ("""Koperasi sekolah mengganti botol sekali pakai dengan sistem isi ulang. Selama empat minggu, jumlah botol yang dibeli koperasi berkurang dari 420 menjadi 160 per minggu. Namun, petugas kebersihan melaporkan bahwa sampah botol di halaman hanya berkurang sedikit. Pengurus menduga sebagian siswa membawa minuman kemasan dari luar. Ketua koperasi mengusulkan pencatatan sumber botol sampah dan survei sederhana sebelum menyusun aturan baru. Seorang anggota ingin langsung melarang semua kemasan, tetapi ketua meminta agar kebutuhan siswa yang belum memiliki botol minum turut dipertimbangkan.""", """
Informasi tersurat|Mudah|Usulan ketua sebelum aturan baru dibuat adalah ...|Mencatat sumber sampah dan melakukan survei|Membeli lebih banyak botol|Menghapus koperasi|Mengganti petugas kebersihan|Usulan ketua disebut secara eksplisit.
Data teks|Mudah|Berapa penurunan pembelian botol per minggu?|260 botol|160 botol|420 botol|580 botol|420 dikurangi 160 sama dengan 260.
Inferensi|Sedang|Mengapa sampah di halaman tidak turun sebanyak pembelian koperasi?|Botol bisa berasal dari luar koperasi|Semua siswa berhenti minum|Koperasi menjual minuman lebih banyak|Petugas tidak pernah membersihkan halaman|Dugaan pengurus menjelaskan selisih, tetapi belum terbukti.
Struktur argumen|Sedang|Fungsi kalimat yang diawali Namun adalah ...|Menunjukkan hasil lain yang membatasi kesimpulan awal|Mengulang angka pembelian|Menyatakan sebab yang sudah pasti|Menutup cerita tanpa hubungan|Kontras memperlihatkan dua indikator berbeda.
Evaluasi|Sulit|Bukti terkuat bagi dugaan pengurus adalah ...|Catatan asal merek atau sumber botol dan informasi pembelian siswa|Jumlah murid yang hadir di kelas|Warna botol isi ulang|Luas lapangan sekolah|Bukti perlu langsung berhubungan dengan sumber botol.
Evaluasi|Sulit|Simpulan yang paling hati-hati adalah ...|Program menurunkan pembelian koperasi; dampak sampah total belum jelas|Program pasti mengurangi semua sampah dengan persentase sama|Program sepenuhnya gagal|Botol dari luar terbukti satu-satunya sumber|Data pembelian tidak otomatis menggambarkan sampah total.
"""),
("SMP",1): ("""Kelompok siswa membuat buku digital tentang sejarah kampung. Mereka menemukan dua keterangan berbeda mengenai tahun pembangunan pasar. Buku peringatan desa menyebut 1978, sedangkan seorang pedagang lama mengingat 1982. Lila menolak menghapus salah satu keterangan. Ia mencatat sumber dan kemungkinan bahwa pembangunan dimulai pada satu tahun, sementara kegiatan jual beli dimulai pada tahun lain. Tim meminta arsip izin bangunan dan foto pembukaan pasar. Jika bukti belum cukup, mereka akan menulis bahwa tahun pembukaan masih perlu diverifikasi.""", """
Informasi tersurat|Mudah|Apa dua tahun yang ditemukan kelompok?|1978 dan 1982|1978 dan 1988|1982 dan 1992|1970 dan 1982|Keduanya muncul dari sumber yang berbeda.
Tujuan|Mudah|Apa produk yang sedang dibuat?|Buku digital sejarah kampung|Pasar baru|Izin jual beli|Album pribadi pedagang|Kalimat pembuka menjelaskan produk.
Inferensi|Sedang|Mengapa dua tanggal dapat sama-sama masuk akal?|Keduanya mungkin merujuk pada peristiwa berbeda|Semua arsip selalu keliru|Pedagang pasti berbohong|Pasar tidak pernah dibangun|Lila membedakan awal pembangunan dan awal aktivitas.
Makna istilah|Sedang|Makna diverifikasi adalah ...|Diperiksa kebenarannya dengan bukti|Disembunyikan dari pembaca|Dipilih secara acak|Dihapus dari sejarah|Verifikasi membutuhkan pemeriksaan bukti.
Evaluasi|Sulit|Mengapa mencantumkan sumber penting?|Pembaca dapat menilai asal dan kekuatan keterangan|Agar satu sumber otomatis benar|Agar buku lebih panjang saja|Agar konflik fakta tidak terlihat|Sumber membuat klaim dapat diperiksa.
Evaluasi|Sulit|Tindakan paling ilmiah bila arsip tidak ditemukan adalah ...|Melaporkan ketidakpastian secara terbuka|Memilih tahun yang terdengar menarik|Mengarang foto pembukaan|Menghapus semua sejarah pasar|Ketidakpastian harus dilaporkan, bukan ditutupi.
"""),
("SMP",2): ("""Arman ingin memenangi lomba poster lingkungan. Temannya menawarkan gambar yang sudah jadi dari internet dan menyarankan agar nama pembuat dihapus. Arman menolak. Ia berpendapat poster sederhana yang dibuat sendiri lebih bermakna. Mereka akhirnya mengamati saluran air di sekitar sekolah, membuat sketsa, dan menuliskan sumber data kebersihan. Hasil mereka tidak memperoleh juara pertama, tetapi juri memuji gagasan yang dapat diterapkan. Temannya mengakui bahwa proses tersebut membuatnya memahami masalah lingkungan lebih baik daripada sekadar menyalin gambar.""", """
Informasi tersurat|Mudah|Apa tawaran awal teman Arman?|Menggunakan gambar internet dan menghapus nama pembuat|Mengamati saluran air|Membuat poster bersama juri|Membeli peralatan baru|Tawaran awal tertera dalam kalimat kedua.
Alur|Mudah|Apa yang terjadi setelah Arman menolak?|Mereka melakukan pengamatan dan membuat sketsa|Arman berhenti berlomba|Juri membatalkan lomba|Mereka mencetak gambar yang ditawarkan|Tim beralih ke proses karya sendiri.
Inferensi|Sedang|Konflik utama tokoh berhubungan dengan ...|Keinginan menang versus integritas berkarya|Pemilihan lokasi sekolah|Harga alat gambar|Peraturan perjalanan|Arman menghadapi pilihan antara jalan pintas dan kejujuran.
Watak|Sedang|Perubahan sikap teman tampak saat ia ...|Mengakui manfaat proses pengamatan|Menghapus sumber data|Membeli gambar baru|Menyalahkan juri|Ia menyadari manfaat belajar dari proses.
Evaluasi|Sulit|Apa bukti bahwa kualitas karya tidak hanya ditentukan peringkat?|Juri memuji gagasan yang dapat diterapkan meski tidak juara pertama|Arman ingin menang|Temannya mengusulkan gambar internet|Lomba diadakan di sekolah|Pujian juri memberi bukti nilai di luar peringkat.
Apresiasi|Sulit|Pesan yang paling relevan untuk kerja kelompok adalah ...|Utamakan proses jujur, bukti, dan pembelajaran|Utamakan hasil dengan segala cara|Jangan menerima masukan juri|Kemenangan selalu membuktikan kejujuran|Cerita menekankan integritas dan pemahaman.
"""),
("SMA",0): ("""Sebuah kota menggratiskan angkutan umum pada akhir pekan selama tiga bulan. Survei mencatat kenaikan penumpang 35 persen dibanding periode sebelumnya. Pada saat yang sama, pusat perbelanjaan mengadakan festival dan harga bahan bakar meningkat. Pemerintah kota menyatakan kebijakan tarif berpotensi mendorong penggunaan angkutan umum, tetapi belum menyimpulkan dampaknya terhadap kemacetan. Peneliti mengusulkan pembandingan dengan rute yang tidak digratiskan serta pencatatan perjalanan kendaraan pribadi. Program dinilai berhasil jika bukan sekadar mengalihkan waktu perjalanan pengguna lama.""", """
Informasi tersurat|Mudah|Perubahan apa yang tercatat selama program?|Penumpang naik 35 persen|Kemacetan turun 35 persen|Harga bahan bakar turun|Semua rute digratiskan|Teks hanya melaporkan kenaikan penumpang.
Tujuan teks|Mudah|Fokus teks adalah ...|Evaluasi kebijakan angkutan umum|Riwayat pembangunan mal|Cara menghitung pajak|Jadwal festival|Seluruh paragraf membahas indikator kebijakan.
Inferensi|Sedang|Mengapa festival dan harga bahan bakar disebut?|Keduanya mungkin faktor lain yang memengaruhi jumlah penumpang|Keduanya hasil langsung kebijakan|Keduanya tidak berkaitan dengan perjalanan|Keduanya membuktikan kemacetan turun|Faktor luar menyulitkan atribusi perubahan.
Struktur argumen|Sedang|Fungsi kata tetapi pada pernyataan pemerintah adalah ...|Membedakan potensi kebijakan dari kesimpulan yang belum teruji|Menegaskan kepastian kausal|Menghapus data survei|Menjelaskan jadwal festival|Ada perbedaan antara peluang dan bukti.
Evaluasi|Sulit|Ukuran yang lebih langsung untuk menguji pengurangan kemacetan adalah ...|Perubahan arus kendaraan pribadi pada waktu dan lokasi sebanding|Jumlah poster kebijakan|Jumlah penumpang saja|Harga tiket sebelum program saja|Indikator lalu lintas lebih langsung menjawab kemacetan.
Evaluasi|Sulit|Simpulan yang paling tepat adalah ...|Kenaikan penumpang teramati, tetapi sebab dan dampak lalu lintas perlu diuji|Kebijakan terbukti satu-satunya penyebab|Festival membuktikan program gagal|Kemacetan pasti turun persentase sama|Data observasi belum memisahkan penyebab atau ukuran dampak.
"""),
("SMA",1): ("""Sebuah sekolah menerapkan pengumpulan tugas digital. Guru merasa waktu koreksi berkurang, sedangkan sebagian siswa melaporkan kesulitan mengunggah tugas dari rumah. Evaluasi awal menggunakan catatan tugas yang berhasil masuk, sehingga siswa tanpa akses stabil tampak lebih jarang mengerjakan tugas. Konselor menyarankan agar sekolah menyediakan opsi pengumpulan luring dan membandingkan kualitas pekerjaan, bukan semata jumlah unggahan. Ia menolak menyamakan kemampuan akademik dengan kemampuan mengakses perangkat.""", """
Informasi tersurat|Mudah|Masalah sebagian siswa adalah ...|Kesulitan mengunggah tugas dari rumah|Tidak adanya guru|Tugas telah dilarang|Tidak ada penilaian apa pun|Masalah akses disebut langsung.
Informasi tersurat|Mudah|Solusi apa yang disarankan konselor?|Opsi pengumpulan luring|Menambah syarat perangkat|Menghapus semua tugas|Mengurangi jumlah guru|Konselor memberi opsi di luar pengumpulan digital.
Inferensi|Sedang|Mengapa catatan unggahan dapat menyesatkan?|Tidak semua pekerjaan yang dibuat berhasil diunggah|Semua pekerjaan luring pasti salah|Guru tidak pernah menerima tugas|Jumlah unggahan tidak pernah berubah|Akses adalah faktor yang memengaruhi catatan.
Makna konsep|Sedang|Pembedaan utama yang dibuat konselor adalah ...|Kompetensi akademik dan keterjangkauan akses|Kualitas guru dan warna perangkat|Tugas rumah dan jadwal libur|Jumlah siswa dan luas sekolah|Konselor menolak menyamakan kedua hal tersebut.
Evaluasi|Sulit|Data mana yang dapat menguji apakah perbedaan unggahan mencerminkan kualitas akademik?|Hasil penilaian setara termasuk pekerjaan luring|Jumlah perangkat sekolah saja|Total unggahan tanpa identitas akses|Jumlah pesan pengingat|Penilaian setara dan akses alternatif mengurangi bias pengukuran.
Evaluasi|Sulit|Prinsip evaluasi yang didukung bacaan adalah ...|Instrumen harus mengukur kompetensi yang dimaksud, bukan hambatan akses|Teknologi selalu memperbaiki nilai|Siswa yang jarang unggah pasti malas|Efisiensi lebih penting daripada validitas|Indikator perlu selaras dengan konstruk yang hendak diukur.
"""),
("SMA",2): ("""Perpustakaan wilayah berencana menutup cabang dengan jumlah peminjaman terendah. Seorang analis menemukan bahwa cabang tersebut melayani wilayah dengan akses internet buruk, bahkan ruang baca sering penuh saat musim ujian. Jumlah buku yang dipinjam tercatat rendah karena banyak pengunjung membaca di tempat. Pihak pengelola menimbang biaya operasional, jumlah pengguna unik, jarak ke cabang alternatif, dan kemungkinan ruang serbaguna. Mereka menunda keputusan hingga kebutuhan masyarakat dapat dipetakan lebih menyeluruh.""", """
Informasi tersurat|Mudah|Dasar usulan penutupan awal adalah ...|Jumlah peminjaman terendah|Jumlah pengunjung tertinggi|Kualitas udara|Jarak ke sekolah saja|Usulan awal menggunakan peminjaman.
Informasi tersurat|Mudah|Mengapa sebagian pengunjung tidak meminjam buku?|Mereka membaca di tempat|Mereka tidak diperbolehkan masuk|Cabang tidak memiliki buku|Buku hanya dijual|Teks menyebut kebiasaan membaca di tempat.
Inferensi|Sedang|Apa kelemahan indikator awal?|Tidak menangkap seluruh manfaat perpustakaan|Peminjaman tidak bisa dihitung|Biaya selalu sama|Membaca di tempat tidak berguna|Indikator pinjam mengabaikan pengguna ruang baca.
Struktur argumen|Sedang|Peran temuan analis adalah ...|Memberikan bukti yang menantang dasar keputusan awal|Mengonfirmasi semua cabang perlu ditutup|Mengubah fungsi perpustakaan menjadi toko|Menghapus kebutuhan evaluasi|Temuan mengungkap dimensi layanan yang tidak tercatat.
Evaluasi|Sulit|Jika cabang ditutup, data paling berguna untuk menilai dampak akses adalah ...|Waktu tempuh pengguna ke layanan alternatif dan ketersediaannya|Warna gedung baru|Jumlah lemari kosong saja|Nama petugas|Akses alternatif menentukan apakah layanan tetap terjangkau.
Evaluasi|Sulit|Simpulan paling dapat dipertanggungjawabkan adalah ...|Keputusan membutuhkan beberapa indikator, bukan hanya jumlah pinjaman|Cabang pasti harus ditutup|Cabang pasti menguntungkan|Semua cabang memiliki kebutuhan sama|Teks menyatakan pertimbangan berbagai indikator sebelum keputusan.
"""),
("ENG",0): ("""A coastal school began a weekly beach survey to understand plastic waste. Students collected identical categories of items from the same stretch of sand. After a storm, the number of bottles doubled, although the nearby shops had not changed their sales. The students suspected that tides carried litter from other areas. Their teacher asked them to compare several weeks and record weather conditions before proposing a local ban. The aim was to identify the likely sources of waste, not simply to collect impressive numbers.""", """
Explicit information|Mudah|How often did students survey the beach?|Weekly|Daily|Monthly|Once a year|The first sentence states the frequency.
Explicit information|Mudah|What happened after a storm?|The number of bottles doubled|All shops closed|The beach became longer|Students changed their categories|The text directly reports an increase.
Inference|Sedang|Why did the teacher ask students to record weather?|Weather might affect the amount of litter independently of local sales|Weather would identify every bottle owner|Weather data would replace all observations|Weather proves the shops are responsible|Weather may be a competing explanation.
Vocabulary|Sedang|The word likely is closest in meaning to ...|Probable|Impossible|Unrelated|Certain|Likely means probable rather than certain.
Evaluation|Sulit|Which evidence would best test the tidal-source hypothesis?|Comparable counts at different tide and weather conditions|Shop opening hours only|Number of school desks|A picture of one bottle|Repeated comparable observations test the hypothesis.
Evaluation|Sulit|What conclusion is justified so far?|Litter increased after a storm; its source remains uncertain|Local shops caused all litter|A ban has already worked|Tides caused every bottle|Observation alone does not establish the precise source.
"""),
("ENG",1): ("""A community garden introduced a booking system for shared tools. At first, volunteers thought fewer tools were being used because fewer bookings appeared online. A caretaker noticed that some elderly gardeners asked neighbors to book on their behalf. The organizers added a paper log and compared both records. They discovered that tool use had not fallen as sharply as the online figures suggested. The revised system kept digital booking but also supported people who preferred assistance in person.""", """
Explicit information|Mudah|What did the garden introduce?|A booking system for shared tools|A new train service|A ban on gardening|A paid television service|The opening sentence identifies the system.
Explicit information|Mudah|What did organizers add?|A paper log|A new fence|A weather station|A second garden|The text explicitly mentions the paper log.
Inference|Sedang|Why were the online numbers misleading?|Some use was not recorded as separate online bookings|No tools existed|Every gardener booked twice|The system counted plants instead|Delegated booking can conceal individual use.
Vocabulary|Sedang|On their behalf means ...|For them|Against them|Instead of tools|At their expense|Neighbors acted for the gardeners.
Evaluation|Sulit|Which metric would best reflect tool use?|Actual checkouts across both booking channels|Online sign-ups alone|Garden size alone|Hours spent designing the website|Combining records covers use more completely.
Evaluation|Sulit|Which principle best summarizes the revision?|A system can preserve efficiency while improving access|Digital tools should always be removed|Paper records are never accurate|Only online users deserve services|The solution kept digital booking and added an accessible channel.
"""),
("ENG",2): ("""A student journal reviewed a claim that quiet music improved concentration. Its first article compared two groups, but one group completed easier puzzles and worked in a brighter room. The editor requested a new comparison: identical tasks, similar rooms, and randomly assigned listening conditions. She also suggested measuring both accuracy and time instead of speed alone. The revised experiment did not guarantee a positive result, but it made the conclusion more credible.""", """
Explicit information|Mudah|What was the claim being reviewed?|Quiet music improved concentration|Bright rooms reduced all noise|Puzzles were identical|Journals should avoid experiments|The first sentence gives the claim.
Explicit information|Mudah|What two outcomes did the editor suggest measuring?|Accuracy and time|Age and height|Brightness and color|Volume and temperature|The text explicitly specifies accuracy and time.
Inference|Sedang|Why were identical tasks requested?|Task difficulty might otherwise explain a difference|All puzzles must be easy|It would ensure a positive result|It would remove the need to measure time|Standardization makes alternative explanations less plausible.
Vocabulary|Sedang|Credible is closest in meaning to ...|Trustworthy|Decorative|Unfair|Unlikely to be read|Credible means worthy of belief.
Evaluation|Sulit|Which design best isolates listening conditions?|Random assignment with comparable tasks and rooms|Different tasks in different rooms|Only testing music listeners|Letting participants choose all conditions|A controlled randomized design reduces confounding.
Evaluation|Sulit|What does the final sentence imply?|A better method strengthens evidence even if the claim is not supported|A rigorous study must prove the original claim|Negative results are useless|The editor already knows the result|Methodological quality is independent of outcome.
"""),
}

def question(subject, topic, level, prompt, correct, distractors, explanation, passage="", seed=""):
    options = [str(correct), *map(str, distractors)]
    assert len(options) in (3, 4, 5) and len(set(options)) == len(options), (prompt, options)
    random.Random(seed + prompt).shuffle(options)
    return dict(subject=subject, topic=topic, level=level, prompt=prompt, passage=passage,
                options=options, key="ABCDE"[options.index(str(correct))], explanation=explanation)

def parse_rows(subject, passage, rows):
    out = []
    for line in rows.strip().splitlines():
        topic, level, prompt, correct, d1, d2, d3, exp = line.split("|")
        out.append(question(subject, topic, level, prompt, correct, [d1,d2,d3], exp, passage))
    return out

def math(level, i):
    s = "Matematika"
    result = []
    def add(topic, diff, prompt, key, others, exp):
        result.append(question(s, topic, diff, prompt, key, others, exp, seed=str(i)))
    if level == "SD":
        a = 24+12*i
        add("Pecahan", "Mudah", f"Dari {a} buku, 3/4 disumbangkan. Berapa buku disumbangkan?", a*3//4,[a//4,a//2,a],f"3/4 × {a} = {a*3//4}.")
        add("KPK", "Mudah", f"Bel A berbunyi setiap {6+2*i} menit dan B setiap {9+3*i} menit. Mulai bersamaan. Berapa menit sampai bersamaan lagi?",18+6*i,[9+3*i,12+4*i,36+12*i],f"KPK dari {6+2*i} dan {9+3*i} adalah {18+6*i}.")
        p=12+2*i; l=8+i
        add("Luas", "Sedang", f"Kebun {p} m × {l} m. Seperempat lahan untuk jalan. Berapa m² yang dapat ditanami?",p*l*3/4,[p*l/4,p*l,p*l/2],f"Luas {p*l}; tiga perempatnya {p*l*3/4} m².")
        a=15+5*i
        add("Data", "Sedang", f"Jumlah buku dipinjam Senin–Kamis: {a}, {a+4}, {a-2}, {a+6}. Rata-rata per hari adalah ...",a+2,[a,a+4,a+8],f"Jumlah = {4*a+8}, dibagi 4 menjadi {a+2}.")
        a=80+20*i
        add("Persen", "Sedang", f"Harga tas Rp{a}.000. Diskon 25%. Berapa ribu rupiah yang dibayar?",a*3//4,[a//4,a//2,a-10],f"Sisa harga 75% × {a} = {a*3//4} ribu.")
        add("Satuan", "Sedang", f"Botol berisi {2+i} L. Setiap gelas menampung 250 mL. Berapa gelas penuh?",(2+i)*4,[(2+i)*2,(2+i)*5,(2+i)*10],f"{2+i} L = {(2+i)*1000} mL, bagi 250.")
        a=9+3*i
        add("Volume", "Sulit", f"Kotak berbentuk kubus sisi {a} cm diisi kubus kecil sisi 3 cm tanpa celah. Berapa kubus kecil?",(a//3)**3,[(a//3)**2,a**2,a**3],f"Ada {a//3} kubus tiap rusuk; pangkat tiga = {(a//3)**3}.")
        a=5+i
        add("Masalah multilangkah", "Sulit", f"Ada {a} kotak berisi 24 pensil. Sebanyak 1/3 diberikan, sisanya dibagi sama kepada 8 kelompok. Tiap kelompok menerima ...",2*a,[3*a,4*a,a],f"Total {a*24}; sisa 2/3 = {a*16}; bagi 8 = {2*a}.")
        a=100+20*i
        add("Penalaran data", "Sulit", f"Target tabungan Rp{a}.000. Minggu pertama terkumpul 40%, minggu kedua 1/4 dari target. Berapa ribu rupiah kekurangannya?",a*35//100,[a*25//100,a*40//100,a*65//100],f"Terkumpul 65%; kekurangan 35% = {a*35//100} ribu.")
        add("Perbandingan", "Sulit", f"Untuk {4+i} paket dibutuhkan {12+3*i} pita. Berapa pita untuk {10+i} paket?",3*(10+i),[2*(10+i),4*(10+i),12+3*i],"Tiap paket butuh 3 pita; kalikan jumlah paket baru.")
    elif level == "SMP":
        a=3+i; b=5+i
        add("Bilangan", "Mudah", f"Nilai (-{a})² − {b} × 2 adalah ...",a*a-2*b,[-a*a-2*b,a*a+2*b,(a-b)*2],f"Pangkat dahulu, lalu perkalian: {a*a} − {2*b}.")
        add("Rasio", "Mudah", f"Pada peta skala 1:{200000+i*100000}, jarak dua kota 6 cm. Jarak sebenarnya dalam km?",12+6*i,[6+3*i,24+12*i,120+60*i],"Kalikan jarak peta dengan penyebut skala, kemudian ubah cm ke km.")
        a=4+i
        add("SPLDV", "Sedang", f"Dua buku dan tiga pulpen seharga Rp{2*a+9}.000. Satu buku dan dua pulpen Rp{a+6}.000. Harga satu buku (ribu rupiah)?",a,[3,a+3,2*a],f"Eliminasi: pulpen 3 ribu, buku {a} ribu.")
        add("Fungsi", "Sedang", f"f(x) = {a}x − 3. Jika f(x) = {a*5-3}, x bernilai ...",5,[3,4,6],f"{a}x = {a*5} sehingga x=5.")
        a=3+i
        add("Barisan", "Sedang", f"Barisan aritmetika mulai {a}, beda {a+2}. Suku ke-12 adalah ...",a+11*(a+2),[a+12*(a+2),12*(a+2),a+10*(a+2)],"Un = a + (n−1)b.")
        m=2+i
        add("Pythagoras", "Sedang", f"Tangga panjang {5*m} m bersandar; kaki berjarak {3*m} m dari dinding. Tinggi ujung tangga?",4*m,[2*m,3*m,5*m],"Terapkan segitiga 3–4–5.")
        add("Peluang", "Sedang", f"Kotak berisi {2*m} merah dan {3*m} biru. Diambil satu bola acak. Peluang merah?", "2/5",["3/5","1/5","2/3"],"Peluang merah = 2m/(5m) = 2/5.")
        a=15+i*5
        add("Statistika", "Sulit", f"Rata-rata 5 angka adalah {a}. Satu angka {a+10} dikeluarkan. Rata-rata 4 angka tersisa?",a-2.5,[a-10,a+2.5,a-5],f"Jumlah lama {5*a}; kurangi {a+10}, bagi 4.")
        a=8+2*i
        add("Geometri", "Sulit", f"Dua persegi sebangun dengan rasio sisi 2:3. Luas kecil {a*4} cm². Luas besar?",a*9,[a*6,a*12,a*16],"Rasio luas adalah 4:9.")
        a=10+2*i
        add("Perbandingan berbalik nilai", "Sulit", f"{a} pekerja menyelesaikan proyek 18 hari dengan laju tetap. Setelah 6 hari, setengah pekerja pindah. Berapa total hari sampai selesai?",30,[24,36,18],"Sisa pekerjaan setara 12 hari pada kapasitas penuh; setengah kapasitas perlu 24 hari. Total 30.")
    else:
        a=2+i
        add("Bilangan", "Mudah", f"Nilai 2^{a+3} / 2^{a} adalah ...",8,[2,4,16],"Kurangi eksponen: 2³ = 8.")
        add("Fungsi", "Mudah", f"f(x)= {a}x+5. Nilai invers f pada {a*7+5} adalah ...",7,[5,6,8],f"Substitusikan {a}x+5={a*7+5}; x=7.")
        b=4+i
        add("Fungsi kuadrat", "Sedang", f"Fungsi y=x²−{2*b}x+{b*b-9}. Nilai minimum y?",-9,[9,-b*b,0],"Lengkapi kuadrat: y=(x−b)²−9.")
        add("Deret", "Sedang", f"Produksi hari pertama {10*a} unit; tiap hari bertambah {a} unit. Total produksi 10 hari?",145*a,[100*a,150*a,190*a],"S10 = 10/2(20a+9a)=145a.")
        add("Trigonometri", "Sedang", f"Jarak horizontal pengamat ke tiang {10*a} m. Sudut elevasi 45° dari tanah datar. Tinggi tiang dari titik pengamatan?",10*a,[5*a,20*a,15*a],"tan 45°=1, sehingga tinggi sama dengan jarak horizontal.")
        add("Transformasi", "Sedang", f"Titik ({a}, −3) dicerminkan terhadap sumbu y lalu ditranslasi (2, 4). Hasil?",f"({2-a}, 1)",[f"({a+2}, 1)",f"({2-a}, −7)",f"({-a-2}, 1)"],"Refleksi memberi (−a,−3), kemudian tambahkan (2,4).")
        if i == 0:
            add("Peluang", "Sedang", "Dua koin seimbang dan satu dadu seimbang dilempar. Peluang kedua koin gambar dan dadu genap?", "1/8",["1/4","1/6","1/2"],"(1/2)³=1/8 karena kejadian independen.")
        elif i == 1:
            add("Peluang", "Sedang", "Dua dadu seimbang dilempar bersama. Peluang jumlah mata dadu tepat 9?", "1/9",["1/6","1/12","1/36"],"Empat pasangan menghasilkan 9, dari 36 kemungkinan: 4/36=1/9.")
        else:
            add("Peluang", "Sedang", "Dari kotak 4 bola merah dan 6 biru, diambil dua tanpa pengembalian. Peluang keduanya merah?", "2/15",["4/25","1/6","3/10"],"(4/10)(3/9)=12/90=2/15.")
        add("Program linear", "Sulit", f"Produksi x dan y memenuhi x+y≤{a*6}, x≤{a*4}, y≤{a*3}, x,y≥0. Laba 5x+4y. Laba maksimum?",28*a,[27*a,24*a,20*a],"Titik (4a,2a) memberi 28a; bandingkan titik sudut lain.")
        add("Deret geometri", "Sulit", f"Mesin bernilai {125*a} juta rupiah, menyusut 20% dari nilai tahun sebelumnya. Nilai setelah 3 tahun (juta)?",64*a,[80*a,100*a,50*a],"125a × 0,8³ = 64a.")
        add("Statistika", "Sulit", f"Kelas A {20*a} siswa rata-rata 70; kelas B {30*a} siswa rata-rata 85. Rata-rata gabungan?",79,[77.5,75,81],"Rata-rata berbobot (20×70+30×85)/50 = 79.")
    return result

ELECTIVES = {
("Ekonomi",0): """
Kelangkaan|Mudah|Dana sekolah terbatas untuk membeli buku dan komputer. Konsep yang menjelaskan keterbatasan pilihan adalah ...|Kelangkaan|Inflasi|Devaluasi|Monopoli|Sumber daya terbatas dibanding kebutuhan.
Biaya peluang|Sedang|Rani dapat bekerja dengan upah Rp150.000 atau mengikuti pelatihan pada jam yang sama. Jika memilih pelatihan, biaya peluang langsungnya adalah ...|Rp150.000 upah yang dilepas|Biaya yang sudah dibayar bulan lalu|Seluruh tabungan|Nilai seluruh pendapatan tahunan|Alternatif terbaik yang dikorbankan ialah upah.
Permintaan dan penawaran|Sedang|Panen cabai meningkat tajam sementara permintaan tetap. Dalam model pasar kompetitif, harga keseimbangan cenderung ...|Turun|Naik|Tetap pasti|Menjadi nol|Pergeseran penawaran ke kanan menurunkan harga keseimbangan.
Makroekonomi|Sedang|IHK naik dari 125 ke 130. Inflasi periode tersebut adalah ...|4%|5%|25%|30%|(130−125)/125×100%=4%.
Ekonomi internasional|Sulit|Rupiah melemah terhadap dolar. Importir Indonesia dengan kontrak USD tetap menghadapi ...|Biaya rupiah lebih tinggi, jika kurs lain tetap|Biaya rupiah selalu lebih rendah|Tidak ada dampak kurs|Harga dolar otomatis nol|Butuh lebih banyak rupiah untuk setiap dolar.
Akuntansi|Sulit|Usaha membeli peralatan tunai Rp8 juta. Dampak pada persamaan akuntansi adalah ...|Total aset tetap, komposisi kas dan peralatan berubah|Aset naik dan utang naik|Modal turun Rp8 juta|Pendapatan bertambah Rp8 juta|Kas turun dan aset peralatan naik sejumlah sama.
""",
("Ekonomi",1): """
Kegiatan ekonomi|Mudah|Pengrajin menjual produk melalui toko. Fungsi utama toko sebagai penghubung produsen dan konsumen adalah ...|Distribusi|Produksi bahan baku|Konsumsi rumah tangga|Penciptaan uang|Distribusi menyalurkan barang.
Biaya peluang|Sedang|Dengan waktu sama, seseorang dapat memperoleh Rp90 ribu dari les atau Rp120 ribu dari desain. Ia memilih les. Biaya peluangnya?|Rp120 ribu|Rp30 ribu|Rp90 ribu|Rp210 ribu|Alternatif terbaik yang ditinggalkan bernilai Rp120 ribu.
Pasar|Sedang|Permintaan Qd=100−2P, penawaran Qs=20+2P. Harga keseimbangan P adalah ...|20|40|60|80|100−2P=20+2P sehingga P=20.
Makroekonomi|Sedang|Bank sentral menaikkan suku bunga kebijakan untuk menekan inflasi permintaan. Mekanisme umumnya adalah ...|Kredit cenderung lebih mahal dan permintaan melemah|Kredit pasti gratis|Permintaan selalu bertambah|Pajak otomatis dihapus|Biaya pinjaman lebih tinggi dapat menekan belanja.
Perdagangan|Sulit|Negara A mampu memproduksi kopi dengan biaya peluang lebih rendah daripada B. Dasar spesialisasi yang dimaksud adalah ...|Keunggulan komparatif|Keunggulan absolut saja|Dumping|Inflasi inti|Keunggulan komparatif didasarkan pada biaya peluang relatif.
Akuntansi|Sulit|Aset Rp55 juta dan kewajiban Rp18 juta. Ekuitas pemilik adalah ...|Rp37 juta|Rp73 juta|Rp18 juta|Rp55 juta|Ekuitas=aset−kewajiban.
""",
("Ekonomi",2): """
Kelangkaan|Mudah|Sebuah desa memiliki anggaran tetap dan harus memilih klinik atau jalan. Ini menggambarkan ...|Kebutuhan memilih akibat sumber daya terbatas|Tidak adanya kebutuhan masyarakat|Uang tidak bernilai|Seluruh proyek dapat dikerjakan tanpa pengorbanan|Kelangkaan mengharuskan prioritas.
Mikroekonomi|Sedang|Harga 10 ribu, jumlah terjual 80 unit. Harga naik menjadi 12 ribu, jumlah terjual 60 unit. Pendapatan total sebelum dan sesudah adalah ...|800 ribu dan 720 ribu|800 ribu dan 960 ribu|600 ribu dan 720 ribu|1.200 ribu dan 800 ribu|Pendapatan=P×Q.
Mikroekonomi|Sedang|Pemerintah menetapkan harga maksimum di bawah harga keseimbangan dan mengikat pasar. Jika faktor lain tetap, kemungkinan terjadi ...|Kelebihan permintaan|Kelebihan penawaran|Tidak ada permintaan|Harga bebas naik di atas batas secara legal|Pada harga rendah Qd biasanya lebih besar dari Qs.
Makroekonomi|Sedang|PDB nominal meningkat 8%, tetapi harga umum juga naik. Apa yang perlu diperiksa untuk menilai kenaikan output?|PDB riil|Jumlah uang kertas saja|Kurs satu hari|Luas wilayah|PDB riil mengoreksi perubahan harga.
Ekonomi internasional|Sulit|Tarif impor meningkatkan harga relatif impor. Dampak yang mungkin bagi produsen lokal bersaing langsung adalah ...|Mendapat perlindungan tetapi konsumen dapat membayar lebih mahal|Semua konsumen pasti lebih diuntungkan|Ekspor langsung selalu melonjak|Barang impor pasti habis|Tarif dapat melindungi produsen sambil menaikkan biaya konsumen.
Akuntansi|Sulit|Penjualan kredit Rp12 juta, harga pokok Rp7 juta. Laba kotor transaksi adalah ...|Rp5 juta|Rp12 juta|Rp7 juta|Rp19 juta|Penjualan dikurangi harga pokok = 5 juta.
""",
("Geografi",0): """
Wilayah|Mudah|Peta dengan skala 1:50.000 menunjukkan jarak 4 cm. Jarak nyata adalah ...|2 km|20 km|200 m|0,02 km|4×50.000 cm=2 km.
Proses fisik|Mudah|Air hujan meresap dari permukaan ke dalam tanah disebut ...|Infiltrasi|Evaporasi|Kondensasi|Abrasi|Infiltrasi adalah masuknya air ke tanah.
Interaksi manusia-lingkungan|Sedang|Permukaan kedap air bertambah di hulu DAS. Dengan hujan sama, dampak yang paling mungkin adalah ...|Limpasan permukaan meningkat|Infiltrasi otomatis meningkat|Debit puncak selalu nol|Air sungai menguap seluruhnya|Permukaan kedap membatasi infiltrasi.
Kependudukan|Sedang|Luas wilayah 80 km² dan penduduk 24.000. Kepadatan aritmetisnya ...|300 jiwa/km²|30 jiwa/km²|3.000 jiwa/km²|1.920.000 jiwa/km²|24.000/80=300.
Mitigasi|Sulit|Kawasan dekat sungai sering banjir. Solusi tata ruang yang menekan paparan adalah ...|Membatasi permukiman baru di zona rawan disertai jalur evakuasi|Memadatkan bangunan di bantaran|Menutup jalur evakuasi|Membuang sampah ke sungai|Mitigasi mengurangi paparan sekaligus meningkatkan kesiapsiagaan.
Peta dan data|Sulit|Untuk menentukan lokasi puskesmas baru yang dapat diakses, lapisan data yang paling langsung dibutuhkan adalah ...|Sebaran penduduk, jaringan jalan, dan fasilitas kesehatan yang ada|Warna logo desa|Jenis huruf peta|Nama jalan tanpa lokasi|Analisis akses memerlukan permintaan dan jaringan transportasi.
""",
("Geografi",1): """
Wilayah|Mudah|Dua daerah memiliki jenis tanah berbeda walau berada dalam provinsi sama. Prinsip yang tampak adalah ...|Diferensiasi area|Keseragaman semua tempat|Kesamaan waktu|Rotasi bumi|Wilayah memiliki karakteristik yang berbeda.
Proses fisik|Mudah|Proses pemindahan material tanah oleh air mengalir disebut ...|Erosi|Kondensasi|Presipitasi|Infiltrasi|Erosi mengikis dan mengangkut material.
Kependudukan|Sedang|Wilayah A memiliki 600 penduduk/km²; B 150 penduduk/km². Kepadatan A dibanding B adalah ...|4 kali|2 kali|0,25 kali|450 kali|600/150=4.
Interaksi wilayah|Sedang|Desa memasok sayur ke kota, kota memasok alat pertanian ke desa. Fenomena ini menunjukkan ...|Interaksi dan saling melengkapi antarwilayah|Isolasi mutlak|Tidak adanya mobilitas|Kesamaan semua fungsi wilayah|Wilayah bertukar barang sesuai kebutuhan dan sumber daya.
Mitigasi|Sulit|Permukiman di lereng curam mengalami retakan tanah setelah hujan. Langkah awal aman adalah ...|Menjauh dari area berisiko dan melapor kepada petugas setempat|Menggali retakan saat hujan|Mengumpulkan warga di kaki lereng|Menunggu sampai longsor terjadi|Menghindari area rawan dan melapor mengurangi risiko.
Penalaran spasial|Sulit|Citra dua tahun berbeda menunjukkan hutan menjadi permukiman. Data tambahan terbaik untuk menguji pengaruhnya pada banjir adalah ...|Curah hujan, debit, perubahan tutupan lahan, dan kondisi drainase|Jumlah akun media sosial|Nama pemilik peta|Harga tiket wisata|Variabel hidrologi dan lahan diperlukan untuk menilai hubungan.
""",
("Geografi",2): """
Peta|Mudah|Garis kontur yang rapat pada peta topografi menandakan ...|Lereng relatif curam|Wilayah datar|Laut sangat dalam tanpa data lain|Batas provinsi|Jarak horizontal kecil untuk perubahan tinggi tertentu.
Proses fisik|Mudah|Lapisan batuan di permukaan mengalami penghancuran tanpa perpindahan. Proses ini disebut ...|Pelapukan|Transportasi|Sedimentasi|Urbanisasi|Pelapukan mengubah batuan di tempatnya.
Kependudukan|Sedang|Penduduk awal 20.000; lahir 600, meninggal 200, masuk 300, keluar 500. Populasi akhir?|20.200|20.400|20.700|19.600|20.000+600−200+300−500=20.200.
Wilayah|Sedang|Wilayah pantai memiliki potensi ikan tetapi rantai dingin kurang. Kebijakan yang paling sesuai adalah ...|Memperbaiki penyimpanan dingin dan akses pasar|Mengabaikan hasil tangkap|Membangun fasilitas salju|Menghapus perdagangan|Infrastruktur sesuai potensi mengurangi kerugian dan meningkatkan akses.
Mitigasi|Sulit|Dua desa menghadapi tingkat bahaya banjir sama. Desa A punya peringatan dini dan jalur evakuasi, B tidak. Dengan paparan setara, risiko cenderung ...|Lebih rendah di A karena kapasitas lebih tinggi|Pasti sama tanpa mempertimbangkan kapasitas|Lebih tinggi di A semata karena peringatan|Nol di kedua desa|Risiko dipengaruhi bahaya, paparan, kerentanan dan kapasitas.
Penalaran spasial|Sulit|Lokasi industri dipilih berdasarkan kedekatan jalan, jauh dari zona rawan, dan tidak mengganggu sumber air. Teknik analisis yang paling sesuai adalah ...|Overlay beberapa lapisan peta kriteria|Mengurutkan nama kota alfabetis|Membandingkan warna spanduk|Memilih acak tanpa data|Overlay SIG menggabungkan berbagai kriteria spasial.
""",
}

def complex_math(level, i):
    # Combination-style complex items are encoded as A–D to match existing server contract.
    subject = "Matematika"
    if level == "SD":
        a = 40 + 20*i
        prompt = f"Dari {a} kelereng, 25% berwarna merah. Tentukan kombinasi benar/salah: (1) Jumlah merah {a//4}. (2) Jumlah bukan merah {a//2}."
        explain = f"Merah {a//4}, bukan merah {a*3//4}. Pernyataan (1) benar dan (2) salah."
        prompt2 = f"Untuk taman persegi sisi {4+i} m, pilih dua pernyataan yang benar: (1) Luas {(4+i)**2} m²; (2) keliling {4*(4+i)} m; (3) luas sama dengan dua kali keliling."
        # For side 4–6, side² != 8*side.
    elif level == "SMP":
        a = 4+i
        prompt = f"f(x) = {a}x + 2. Tentukan kombinasi benar/salah: (1) f(2) = {2*a+2}. (2) f(0) = 0."
        explain = "Substitusi memberi f(2) sesuai pernyataan, dan f(0)=2, bukan 0."
        prompt2 = f"Segitiga siku-siku memiliki sisi {a*3}, {a*4}, {a*5} cm. Pilih dua pernyataan benar: (1) sisi terpanjang {a*5}; (2) luas {6*a*a} cm²; (3) keliling {10*a} cm."
    else:
        a = 2+i
        prompt = f"Deret geometri memiliki a={a} dan r=2. Tentukan kombinasi benar/salah: (1) U4={a*8}. (2) S4={a*16}."
        explain = f"U4={8*a}, S4={15*a}. Jadi benar, salah."
        prompt2 = f"f(x)=x²−{2*a}x+{a*a}. Pilih dua pernyataan benar: (1) nilai minimum 0; (2) sumbu simetri x={a}; (3) f({a})={a*a}."
    exp2 = {"SD":"Luas sisi² dan keliling 4×sisi benar; pernyataan ketiga salah.",
            "SMP":"Sisi miring 5a, luas 6a², keliling 12a. Pernyataan (1) dan (2) benar.",
            "SMA":"f(x)=(x−a)², sehingga (1) dan (2) benar; f(a)=0."}[level]
    q1=question(subject,"PGK kategori","Sedang",prompt,"Benar, Salah",["Benar, Benar","Salah, Benar","Salah, Salah"],explain)
    q2=question(subject,"PGK kombinasi","Sulit",prompt2,"(1) dan (2)",["(1) dan (3)","(2) dan (3)"],exp2)
    return [q1,q2]

def package_id(slug, mode):
    return uuid.uuid5(uuid.NAMESPACE_URL, f"https://hidupberdampak.vercel.app/tka/v1/{slug}/{mode}")

def package(slug, mode):
    level, name, target, _ = PROFILES[slug]
    i = MODES.index(mode)
    passage, rows=READING[level,i]
    qs=parse_rows("Bahasa Indonesia",passage,rows)+math(level,i)+complex_math(level,i)
    if level=="SMA":
        passage, rows=READING["ENG",i]
        qs+=parse_rows("Bahasa Inggris",passage,rows)
        for subject in ("Ekonomi","Geografi"):
            qs+=parse_rows(subject,"",ELECTIVES[subject,i])
    return dict(id=package_id(slug,mode), slug=slug, level=level, name=name, mode=mode,
                title=f"TKA {level} | {mode} 01", questions=qs,
                minutes=(25 if level!="SMA" else 50) if mode!="Daily Practice" else (35 if level!="SMA" else 60))
    
def packages():
    return [package(slug,mode) for slug in PROFILES for mode in MODES]

def is_private(exam_id):
    return str(exam_id) in {str(package_id(slug,mode)) for slug in PROFILES for mode in MODES}
