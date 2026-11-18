# MediaSpec IQ

🌐 **Bahasa:** **Indonesia** | [English](README.en.md)

**Asisten pintar berbasis web untuk membaca kode teknis file video, mengecek apakah video bisa diputar mulus di perangkatmu, memberi perintah perbaikan otomatis, dan menilai efisiensi ukuran filenya.**

---

## Mengapa MediaSpec IQ Dibuat? (5W + 1H)

### 1. Apa itu MediaSpec IQ? (*What*)
Pernah melihat nama file video yang penuh istilah membingungkan seperti `1080p.HEVC.10bit.DDP5.1.Atmos.mkv`? Atau pernah mengalami file video yang **suaranya hilang di TV**, **gambarnya macet/buffering di browser**, atau **ukurannya membengkak ber-gigabyte** tanpa alasan jelas?

**MediaSpec IQ** adalah aplikasi web berbasis **Streamlit** yang menerjemahkan detail teknis tersebut ke bahasa yang mudah dipahami, lalu langsung memberi solusi praktis sebelum kamu memutar, menyimpan, atau membagikan file videomu.

### 2. Mengapa Kamu Membutuhkan Ini? (*Why*)
Di dunia nyata, masalah pemutaran dan penyimpanan video sering terjadi karena hal-hal berikut:
- **Server / Laptop Tiba-tiba Ngos-ngosan & Video Buffering:** Banyak orang mengira video macet karena Wi-Fi lambat. Padahal sering kali penyebabnya adalah perangkat pemutar (seperti Smart TV lama atau browser Safari/Chrome) tidak mengenali format audio/video tertentu, sehingga komputer atau *media server* (Plex/Jellyfin) dipaksa menerjemahkan ulang (*transcoding*) secara langsung dengan beban CPU tinggi.
- **Salah Langkah Memperbaiki File (Buang Waktu Berjam-jam):** Pemula sering melakukan *re-encode* seluruh video berjam-jam (yang juga menurunkan kualitas gambar) hanya karena file `.mkv` tidak terbaca di TV. Padahal, jika isinya sudah `H.264`, cukup ganti wadahnya (*remux* ke `.mp4`) dalam **hitungan detik** tanpa merusak gambar.
- **Boros Penyimpanan (*Storage*) Tanpa Sadar:** Sulit bagi pemula membedakan apakah ukuran file video 4 GB itu memang wajar untuk durasi dan kualitasnya, atau sebenarnya terlalu boros (*bloated*) karena pengaturan *encoding* yang kurang efisien.
- **Alat yang Ada Masih Terpecah & Rumit:** *Library* pembaca nama file hanya jalan di terminal, dokumentasi kecocokan perangkat tersebar di banyak halaman, dan sistem otomatisasi seperti Radarr/Sonarr terlalu rumit hanya untuk mengecek beberapa file.

### 3. Siapa yang Cocok Memakai Ini? (*Who*)
- **Pengguna Pemula & Kolektor Video Pribadi:** Yang ingin memastikan file film, dokumentasi, atau animasi bisa diputar lancar di TV, HP, maupun laptop tanpa drama suara hilang.
- **Pengelola Media Server Rumahan (Plex / Jellyfin / Emby):** Yang ingin menghindari beban *transcoding* berlebih di server.
- **Kreator Video, Editor, & Teknisi Pemula:** Yang butuh pengecekan cepat spesifikasi file serta perintah `ffmpeg` siap pakai tanpa harus menghafal ratusan argumen terminal.

### 4. Kapan Alat Ini Dipakai? (*When*)
- **Sebelum memindahkan/mengarsipkan video** ke hardisk eksternal, NAS, atau *media server*.
- **Saat video bermasalah ketika diputar** (gambar macet, audio tidak keluar, format tidak didukung).
- **Saat merencanakan migrasi koleksi video** ke format yang lebih hemat ruang (misal dari `H.264` ke `HEVC` atau `AV1`).

### 5. Di Mana Aplikasinya Dijalankan? (*Where*)
Langsung melalui **browser web** menggunakan antarmuka interaktif **Streamlit**—bisa dijalankan di laptop/PC lokal maupun di-*deploy* ke *cloud*.

### 6. Bagaimana Cara Kerjanya? (*How*)
1. **Masukkan Data Video:** Tempel daftar nama file video, unggah file daftar CSV/TXT, atau tempel hasil JSON dari `ffprobe` untuk memeriksa isi teknis file yang sesungguhnya.
2. **Pilih Perangkat Target:** Pilih di mana video akan diputar (*Smart TV Lama/Baru, Browser Chrome/Safari, HP Android/iOS, atau Home Theater AVR*).
3. **Lihat Status & Solusi Instan:**
   - **Direct Play ✅** — Aman, langsung putar tanpa beban tambahan.
   - **Audio Transcode ⚠️** — Gambar aman, hanya audio yang perlu disesuaikan (disertai perintah `ffmpeg` instan yang hanya memproses audio dalam beberapa detik).
   - **Full Video Transcode ❌** — Perlu penyesuaian format video agar tidak *buffering*.
4. **Analisis Berbasis Machine Learning:**
   - **Clustering Profil Encoding (K-Means + PCA 2D):** Mengelompokkan file berdasarkan karakter teknisnya (*Hemat Kuota Mobile*, *Streaming Seimbang*, *Arsip Kualitas Tinggi*, atau *Kompatibel Perangkat Lama*).
   - **Estimasi Ukuran Wajar (Regresi):** Membandingkan ukuran file aktual dengan ukuran normal lintas *codec* (mempertimbangkan durasi, resolusi, audio, dan kategori konten seperti Animasi vs *Live-Action*) untuk mendeteksi file yang terlalu boros atau terlalu terkompresi.

---

## Fitur Utama

- **Parser Metadata & Validator `ffprobe`:** Mengurai nama file secara otomatis (`guessit` & `anitopy`) dan membandingkannya dengan spesifikasi stream asli dari JSON `ffprobe`.
- **Matriks Kompatibilitas Perangkat:** Simulasi risiko pemutaran (*Direct Play* vs *Transcode*) pada berbagai jenis perangkat.
- **Generator Perintah `ffmpeg` Siap Pakai:** Memberikan perintah perbaikan yang paling ringan (*remux* `-c copy` atau ubah audio saja `-c:v copy -c:a aac`) agar tidak membuang waktu.
- **Laboratorium ML (Clustering & Regresi):** Pemetaan kluster profil *encoding* dan prediksi rentang ukuran file wajar lintas *codec*.
- **Simulator Hemat Storage & Bandwidth:** Menghitung estimasi kapasitas ruang penyimpanan yang bisa dihemat saat beralih dari `H.264` ke `HEVC` atau `AV1`.

---

## Rencana Struktur Proyek

```text
mediaspec-iq/
├── app.py                        # Halaman utama aplikasi Streamlit
├── pages/
│   ├── 1_Analyzer_and_Fixer.py   # Parsing metadata, cek kompatibilitas & generator ffmpeg
│   ├── 2_Encoding_Clusters.py    # K-Means clustering profil encoding & visualisasi PCA 2D
│   ├── 3_Size_Estimator.py       # Prediksi ukuran wajar lintas codec & deteksi anomali
│   └── 4_Storage_Simulator.py    # Simulasi penghematan storage & bandwidth
├── utils/
│   ├── parser.py                 # Wrapper guessit, anitopy, dan validator ffprobe JSON
│   ├── compatibility.py          # Aturan matriks kompatibilitas & builder perintah ffmpeg
│   └── ml_models.py              # Loader model & pipeline inferensi scikit-learn
├── notebooks/                    # Eksplorasi data, training clustering & regresi
├── data/                         # Dataset metadata publik & benchmark ffprobe
├── models/                       # File model terlatih (.pkl)
├── requirements.txt
├── .gitignore
├── README.md
└── README.en.md
```

---

## Teknologi yang Digunakan

- **Web & Visualisasi:** `Streamlit`, `Pandas`, `NumPy`, `Plotly`
- **Parsing & Metadata:** `guessit`, `anitopy`, skema JSON `ffprobe`, API publik (`TMDB` / `AniList`)
- **Machine Learning:** `scikit-learn`, `joblib`

---

## Cara Menjalankan di Lokal

```bash
# 1. Clone repositori ini
git clone https://github.com/alvitodev/mediaspec-iq.git
cd mediaspec-iq

# 2. Buat dan aktifkan virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 3. Install dependensi
pip install -r requirements.txt

# 4. Jalankan aplikasi Streamlit
streamlit run app.py
```

---

## Roadmap Pengembangan

- [x] Perumusan konsep, analisis celah (*research gap*), dan inisialisasi repositori
- [ ] Pengumpulan dataset metadata teknis (katalog publik, sampel `ffprobe`, dan pengayaan API durasi/kategori)
- [ ] Modul parser (`guessit` + `anitopy`) dan validator JSON `ffprobe`
- [ ] Matriks kompatibilitas perangkat & generator perintah `ffmpeg`
- [ ] Pelatihan & evaluasi model Regresi (estimasi ukuran) dan K-Means (kluster profil encoding)
- [ ] Implementasi antarmuka Streamlit multipage lengkap
