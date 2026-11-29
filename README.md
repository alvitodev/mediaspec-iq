# MediaSpec IQ

🌐 **Bahasa:** **Indonesia** | [English](README.en.md) | 📐 [Flowchart & Wireframe UI](DESIGN.md)

**Aplikasi web berbasis Flask untuk memindai kemampuan codec & kecepatan jaringan perangkatmu, menganalisis spesifikasi file video (termasuk teks MediaInfo / `.nfo`, nama file, & `ffprobe`), mendeteksi risiko *buffering/transcoding* (Video, Audio, Subtitle, & Bandwidth), serta memberi rekomendasi settingan player dan perintah `ffmpeg` paling ringan.**

---

## Mengapa MediaSpec IQ Dibuat? (5W + 1H)

### 1. Apa itu MediaSpec IQ? (*What*)
Pernah bingung melihat file video penuh istilah teknis seperti `1080p.HEVC.10bit.DDP5.1.Atmos.mkv` atau log teks **MediaInfo / `.nfo`** yang panjang? Atau pernah memutar video lalu **suaranya hilang di TV**, **video mendadak buffering saat menyalakan subtitle**, atau **ukuran filenya membengkak** tanpa tahu sebabnya?

**MediaSpec IQ** adalah aplikasi web berbasis **Python (Flask) + SQLite** yang menerjemahkan spesifikasi teknis video ke bahasa yang mudah dipahami, membandingkannya dengan kemampuan perangkat & koneksi internetmu, lalu langsung memberi solusi praktis.

### 2. Mengapa Kamu Membutuhkan Ini? (*Why*)
Di dunia nyata, masalah pemutaran video bukan cuma soal "format bagus atau jelek", melainkan kombinasi **4 faktor** yang sering membuat pengguna awam hingga admin server bingung:
- **Buffering Akibat Codec & Subtitle (*Transcoding*):** Smart TV lama atau browser sering tidak mendukung `HEVC 10-bit`, audio `DTS/TrueHD`, atau bahkan **subtitle `ASS`/`PGS`** (yang memaksa server Plex/Jellyfin menempelkan subtitle ulang ke video / *burn-in transcoding* sehingga CPU 100%).
- **Buffering Akibat Bandwidth Tidak Cukup:** Meski *codec* cocok (*Direct Play*), jika bitrate video (misal 25 Mbps) lebih besar daripada kecepatan Wi-Fi/internetmu (misal 15 Mbps), pemutaran *streaming* tetap akan putus-putus.
- **Salah Langkah Memperbaiki File:** Pemula sering melakukan *re-encode* seluruh video berjam-jam (yang merusak kualitas gambar) hanya karena `.mkv` tidak terbaca di TV—padahal cukup ganti wadah (*remux* `-c copy`) atau ubah audionya saja dalam **hitungan detik**.
- **Ukuran File Boros (*Bloated*) Tanpa Sadar:** Dengan model *Machine Learning* yang dilatih dari multi-source dataset video legal, pengguna bisa mengetahui apakah ukuran sebuah file masih wajar untuk durasi, resolusi, dan *codec*-nya.

### 3. Siapa yang Cocok Memakai Ini? (*Who*)
- **Pengguna Pemula & Kolektor Video Pribadi:** Memastikan film, animasi, atau dokumentasi bisa diputar lancar di TV, HP, atau laptop tanpa drama suara hilang atau *lag*.
- **Admin Media Server Rumahan (Plex / Jellyfin / Emby):** Memaksimalkan *Direct Play* (termasuk deteksi risiko subtitle `ASS`/`PGS` dan kecukupan *bandwidth*) untuk mencegah lonjakan CPU server.
- **Editor Video, Kreator, & Teknisi Pemula:** Cek cepat kesiapan spesifikasi file serta generator perintah `ffmpeg` siap *copy-paste*.

### 4. Kapan Alat Ini Dipakai? (*When*)
- **Sebelum memilih, menyimpan, atau memindahkan video** ke hardisk/NAS/media server.
- **Saat video bermasalah ketika diputar** (bisu, layar hitam, patah-patah saat *streaming* atau saat menyalakan subtitle).
- **Saat merencanakan migrasi koleksi video** ke *codec* yang lebih hemat ruang (`H.264` → `HEVC` / `AV1`).

### 5. Di Mana Aplikasinya Dijalankan? (*Where*)
Langsung di **browser web** dengan backend **Flask + SQLite** (bisa dijalankan lokal sebagai *self-hosted tool* maupun di-*deploy* ke server web).

### 6. Bagaimana Cara Kerjanya? (*How*)

```mermaid
flowchart LR
    A["1. Auto-Scan Perangkat & Jaringan<br/>(MediaCapabilities + Speedtest + Klip Uji)"] --> B["2. Input Media<br/>(MediaInfo/.nfo / Nama File / ffprobe)"]
    B --> C["3. Mesin Analisis 3 Lapis<br/>(Codec + Subtitle ASS/PGS + Bandwidth)"]
    C --> D["4a. Rekomendasi 2 Jalur<br/>(Setting Player + Perintah ffmpeg)"]
    C --> E["4b. Analisis ML<br/>(Regresi Ukuran + K-Means Profil)"]
    D --> F["5. SQLite History & Dashboard<br/>(Riwayat Audit + Simulator Storage)"]
    E --> F
```

Detail lengkap **Flowchart Alur Pengguna, Arsitektur Sistem, Skema Database, dan Wireframe UI** tersedia di **[DESIGN.md](DESIGN.md)**.

---

## Fitur Utama

1. **Auto-Scan Perangkat + Speedtest Ringan + Tes Klip Codec:**
   - Memindai dukungan `H.264`, `HEVC`, `VP9`, `AV1`, *Hardware Acceleration*, dan `HDR` otomatis via browser (`navigator.mediaCapabilities` & WebGL).
   - **Uji Bandwidth / Speedtest Ringan** untuk mengecek apakah koneksi cukup untuk *streaming* bitrate video (dengan margin aman 1.25×–1.5×).
   - **Tes Putar Klip Sampel (3 detik)** untuk mengukur *dropped frames* (`getVideoPlaybackQuality`) secara nyata di perangkat user.
2. **Multi-Input Parser (MediaInfo / `.nfo`, Nama File, `ffprobe` JSON, Manual):**
   - Mendukung *paste* teks standar **MediaInfo** / unggah file **`.nfo`** (mengekstrak Video, Audio, **Subtitle**, Durasi, Ukuran, & Bitrate asli), *batch* nama file (`guessit` & `anitopy`), serta output JSON `ffprobe`.
3. **Evaluasi 3 Lapis + Rekomendasi 2 Jalur:**
   - Menilai kecocokan **Video/Audio Codec**, **Risiko Subtitle Burn-in (`ASS`/`PGS`)**, dan **Kecukupan Bandwidth**.
   - **Jalur Tanpa Konversi:** Rekomendasi *player* (`mpv`, `VLC`, `PotPlayer`), ekstensi (*HEVC Video Extensions*), pemakaian subtitle `.SRT`, atau pengaturan *Hardware Decoding*.
   - **Jalur Perbaikan File:** Generator perintah `ffmpeg` paling ringan (*remux* `-c copy`, konversi audio `-c:v copy -c:a aac`, atau strip/ekstrak subtitle).
4. **Laboratorium ML (Multi-Source Dataset Legal):**
   - **Regresi Estimasi Ukuran Wajar:** Mendeteksi file yang terlalu boros (*bloated*) atau terlalu terkompresi (*over-compressed*).
   - **K-Means Clustering + PCA 2D:** Mengelompokkan profil *encoding* (*Compact Mobile, Balanced Streaming, High-Bitrate Archival, Legacy Compatible*).
5. **Simulator Hemat Storage & Riwayat Audit (SQLite):** Proyeksi penghematan GB/TB dan *bandwidth* saat migrasi *codec*, serta pencatatan riwayat audit di SQLite.

---

## Sumber Dataset Pelatihan (100% Legal & Multi-Sumber)
Agar model ML akurat untuk codec lama maupun modern (`H.264`, `HEVC 10-bit`, `VP9`, `AV1`, 720p–4K), dataset dibangun dari gabungan 3 sumber terbuka:
1. **Internet Archive Public JSON API (`archive.org/metadata/{id}`):** Ratusan metadata video domain publik/terbuka dengan durasi dan ukuran aktual.
2. **Dataset Riset Video Compression Terbuka:** Referensi benchmark modern lintas resolusi & kategori konten (**YouTube-UGC**, **SEPE-8K-Dataset**, **INRS Audiovisual Quality Dataset**).
3. **Benchmark *Encoding Sweep* Lokal (`ffmpeg`/`ffprobe`):** Eksperimen terukur pada klip *open-source* (**Blender Open Movies / Xiph Derf's Collection**) untuk variasi `H.264`, `HEVC 8/10-bit`, `VP9`, `AV1`, dan format audio modern.

*(Aplikasi tidak melakukan scraping ke situs tracker mana pun; pemrosesan teks MediaInfo/`.nfo` dilakukan murni atas teks yang dimasukkan sendiri oleh pengguna.)*

---

## Rencana Struktur Proyek (Flask)

```text
mediaspec-iq/
├── app.py                        # Entry point aplikasi Flask
├── config.py                     # Konfigurasi aplikasi & path SQLite
├── core/
│   ├── database.py               # Inisialisasi SQLite (device_profiles, audit_history, benchmarks)
│   ├── parser.py                 # Parser MediaInfo/.nfo, guessit, anitopy, & JSON ffprobe
│   ├── compatibility.py          # Evaluasi 3 lapis (codec, subtitle, bandwidth) & builder ffmpeg
│   └── ml_service.py             # Inferensi model Regresi & K-Means (.pkl)
├── scripts/
│   └── build_dataset.py          # Pengumpulan & penggabungan multi-source dataset legal
├── notebooks/
│   └── train_models.ipynb        # EDA, training K-Means + PCA & Regresi ukuran file
├── data/                         # Dataset CSV bersih multi-sumber
├── models/                       # Model terlatih (.pkl)
├── templates/                    # Template Jinja2 (base, index, benchmarks, simulator, history)
├── static/
│   ├── css/                      # Styling UI
│   ├── js/                       # MediaCapabilities scanner, speedtest, sample player & Chart.js
│   └── samples/                  # Klip uji open-source kecil (3 detik) untuk tes playback
├── DESIGN.md                     # Flowchart lengkap & Wireframe UI
├── requirements.txt
├── .gitignore
├── README.md
└── README.en.md
```

---

## Teknologi yang Digunakan

- **Backend & Database:** Python, `Flask`, `Jinja2`, `SQLite`
- **Frontend & Browser Diagnostics:** HTML5, Tailwind CSS (CDN), Vanilla JS, **Media Capabilities API**, `getVideoPlaybackQuality()`, `Chart.js` / `Plotly.js`
- **Metadata Parsing:** Parser teks **MediaInfo / `.nfo`**, `guessit`, `anitopy`, skema JSON `ffprobe`, `requests`
- **Data Science & ML:** `pandas`, `numpy`, `scikit-learn`, `joblib`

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

# 4. Jalankan server Flask
python app.py
```

Akses aplikasi melalui browser di `http://127.0.0.1:5000`.

---

## Roadmap Pengembangan

- [x] Perumusan konsep 5W+1H, *research gap*, flowchart 3 lapis, dan wireframe UI (`DESIGN.md`)
- [ ] Pipeline pengumpulan multi-source dataset legal (`scripts/build_dataset.py`)
- [ ] Skema database SQLite (`device_profiles`, `audit_history`, `media_benchmarks`)
- [ ] Parser teks MediaInfo / `.nfo`, `guessit`/`anitopy`, `ffprobe` JSON & mesin evaluasi 3 lapis
- [ ] Pelatihan model ML (Regresi estimasi ukuran & K-Means profil encoding)
- [ ] Implementasi penuh Flask UI + Browser Auto-Scan + Speedtest + Sample Playback Test
