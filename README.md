# MediaSpec IQ

🌐 **Bahasa:** **Indonesia** | [English](README.en.md) | 📐 [Flowchart & Wireframe UI](DESIGN.md) | 🎨 [Desain Figma](https://www.figma.com/design/IBsoYiaEgBcSgHA6WqR4xA)

**Aplikasi web berbasis Flask untuk memindai kemampuan codec & kecepatan internet nyatamu (Cloudflare Edge), memeriksa spesifikasi asli berkas/folder video via `ffprobe` atau teks MediaInfo/`.nfo` (termasuk Dolby Vision, HDR10, Atmos, & Subtitle), mendeteksi risiko *buffering/transcoding*, serta memberi rekomendasi settingan player dan perintah `ffmpeg` paling ringan.**

---

## Mengapa MediaSpec IQ Dibuat? (5W + 1H)

### 1. Apa itu MediaSpec IQ? (*What*)
Pernah melihat nama berkas video penuh kode teknis seperti `2160p.WEB-DL.DDP5.1.DV.HDR.HEVC.mkv` atau laporan teks **MediaInfo / `.nfo`** yang panjang? Atau pernah memutar video lalu **suaranya hilang di TV**, **video mendadak buffering saat menyalakan subtitle**, **warna terlihat ungu/pucat karena Dolby Vision**, atau **ukuran filenya membengkak** tanpa tahu sebabnya?

**MediaSpec IQ** adalah aplikasi web berbasis **Python (Flask) + SQLite** yang menerjemahkan spesifikasi teknis video ke bahasa yang mudah dipahami, membandingkannya dengan kemampuan perangkat & koneksi internet nyatamu, lalu langsung memberi solusi praktis.

### 2. Mengapa Kamu Membutuhkan Ini? (*Why*)
- **Buffering Akibat Codec, HDR, & Subtitle (*Transcoding*):** Smart TV lama atau browser sering tidak mendukung `HEVC 10-bit`, **Dolby Vision Profile 5**, audio `DTS/TrueHD/E-AC-3 Atmos`, atau **subtitle `ASS`/`PGS`** (yang memaksa server Plex/Jellyfin menempelkan subtitle ulang ke video / *burn-in transcoding* sehingga CPU 100%).
- **Buffering Akibat Bandwidth Tidak Cukup:** Meski *codec* cocok (*Direct Play*), jika bitrate video (misal 15 Mbps) lebih besar daripada kecepatan internetmu (misal 11 Mbps), pemutaran *streaming* tetap akan putus-putus.
- **Salah Langkah Memperbaiki File:** Pemula sering melakukan *re-encode* seluruh video berjam-jam (yang merusak kualitas gambar) hanya karena `.mkv` tidak terbaca di TV (padahal cukup ganti wadah *remux* `-c copy` atau ubah audionya saja dalam **hitungan detik**).
- **Ukuran File Boros (*Bloated*) Tanpa Sadar:** Dengan model *Machine Learning* yang dilatih dari dataset metadata video legal, pengguna bisa mengetahui apakah ukuran sebuah file masih wajar untuk durasi, resolusi, dan *codec*-nya.

### 3. Siapa yang Cocok Memakai Ini? (*Who*)
- **Pengguna Pemula & Kolektor Video Pribadi:** Memastikan film, animasi, atau dokumentasi bisa diputar lancar di TV, HP, atau laptop tanpa drama suara hilang atau *lag*.
- **Admin Media Server Rumahan (Plex / Jellyfin / Emby):** Memaksimalkan *Direct Play* (termasuk deteksi risiko subtitle `ASS`/`PGS`, Dolby Vision fallback, dan kecukupan *bandwidth*) untuk mencegah lonjakan CPU server.
- **Editor Video, Kreator, & Teknisi Pemula:** Cek cepat kesiapan spesifikasi file serta generator perintah `ffmpeg` siap *copy-paste*.

### 4. Kapan Alat Ini Dipakai? (*When*)
- **Sebelum memilih, menyimpan, atau memindahkan video** ke hardisk/NAS/media server.
- **Saat video bermasalah ketika diputar** (bisu, warna ungu/pucat, patah-patah saat *streaming* atau saat menyalakan subtitle).
- **Saat merencanakan migrasi koleksi video** ke *codec* yang lebih hemat ruang (`H.264` → `HEVC` / `AV1`).

### 5. Di Mana Aplikasinya Dijalankan? (*Where*)
Langsung di **browser web** dengan backend **Flask + SQLite** (mode *self-hosted* di komputer lokal untuk inspeksi langsung berkas/folder via `ffprobe`, atau di-*deploy* ke server publik dengan `ALLOW_LOCAL_PROBE=0`).

### 6. Bagaimana Cara Kerjanya? (*How*)

```mermaid
flowchart LR
    A["1. Input Media<br/>(Folder/File ffprobe, MediaInfo/.nfo,<br/>Nama File, atau Manual)"] --> B["2. Target Perangkat & Koneksi<br/>(Auto-Scan Browser / Profil SQLite<br/>+ Speedtest Cloudflare Nyata)"]
    B --> C["3. Mesin Analisis 3 Lapis<br/>(Codec/DV/HDR + Subtitle + Bandwidth)"]
    C --> D["4a. Rekomendasi 2 Jalur<br/>(Setting Player + Perintah ffmpeg)"]
    C --> E["4b. Analisis ML<br/>(RandomForest Regresi + K-Means)"]
    D --> F["5. SQLite History & Dashboard<br/>(Riwayat Audit + Simulator Storage)"]
    E --> F
```

Detail lengkap **Flowchart Alur Pengguna, Arsitektur Sistem, Skema Database, dan Wireframe UI** tersedia di **[DESIGN.md](DESIGN.md)**.

---

## Fitur Utama

1. **Alur Terpandu 3 Langkah + Ikon SVG:** Antarmuka bertahap (*1. Masukkan Sumber Media → 2. Pilih Perangkat Tujuan → 3. Hasil Diagnosa & Solusi*) dengan mode terang (*Light Chassis*) & mode gelap (*Dark Rack*) yang responsif di desktop, tablet, dan mobile.
2. **Inspeksi Berkas/Folder Lokal (`ffprobe`) & Multi-Input:**
   - Membaca berkas tunggal maupun satu folder episode langsung lewat `ffprobe` (mendeteksi **Dolby Vision Profile 5/7 FEL/8.1**, **HDR10**, **Dolby Digital Plus + Atmos**, jumlah channel audio, dan seluruh track subtitle).
   - Mendukung juga teks **MediaInfo / `.nfo`**, *batch* nama berkas (`guessit` & `anitopy`), JSON `ffprobe`, dan input manual.
3. **Auto-Scan Browser + Speedtest Nyata (Multi-CDN) + Tes Klip 3 Detik:**
   - Memindai dukungan `H.264`, `HEVC`, `VP9`, `AV1`, *Hardware Acceleration*, dan `HDR` otomatis via `navigator.mediaCapabilities` & WebGL.
   - **Speedtest Nyata (`POST /api/speedtest`):** Mengukur latensi dan *download throughput* asli dengan *fallback* multi-CDN (**Cloudflare Edge**, **Hetzner CDN**, **OVH Proof**), bukan *loopback localhost*.
   - **Tes Klip Sampel (3 detik):** Memutar klip `H.264`, `HEVC`, dan `VP9` langsung di browser untuk mengukur `droppedVideoFrames`.
4. **Evaluasi 3 Lapis + Matriks Rumah Tangga + Rekomendasi 2 Jalur:**
   - Menilai kecocokan **Video/HDR/Audio/DV Profile 7 FEL**, **Risiko Cascade Audio+Subtitle (`ASS`/`PGS`)**, dan **Margin Aman Bandwidth (1.35×)**.
   - **Household Multi-Device Matrix:** Menampilkan status *Direct Play* / *Remux* / *Transcode* di profil hasil scan browser + 7 profil perangkat tersimpan secara bersamaan.
   - **Jalur Tanpa Konversi:** Rekomendasi *player* (`mpv`, `VLC`, `PotPlayer`), HDR tone-mapping, atau pemakaian subtitle `.SRT`.
   - **Jalur Perbaikan File:** Generator perintah `ffmpeg` paling ringan (*remux* `-c copy` + `-tag:v hvc1`, konversi audio `-c:v copy -c:a aac`, strip subtitle `-sn`, serta **Dual-Audio non-destruktif** yang mempertahankan *track lossless* asli sambil menambah *track* `AAC` kompatibel).
5. **Laboratorium ML & Simulator Storage (408 Sampel Nyata; 399 Dipakai Training):**
   - **Regresi (`GradientBoostingRegressor`):** **$R^2 = 0.7153$**, MAE = `2961.12 kbps`, RMSE = `5600.98 kbps` untuk estimasi ukuran wajar lintas *codec* (`H.264`, `HEVC`, `VP9`, dan **`AV1` terlatih langsung**) dengan kontrol `source_origin`.
   - **K-Means Clustering ($K=4$) + PCA 2D:** **Silhouette Score = `0.5237`** untuk pemetaan profil *encoding*.
6. **Asisten Tanya Cepat (Gemini + Protokol A2UI) & UI Craft:**
   - Widget *chatbot* hemat token berbasis **`gemini-3.5-flash-lite`** yang merespons dalam format deklaratif **A2UI** (`surfaceUpdate` + `beginRendering` dengan katalog `Card`, `Column`, `Row`, `Text`, `Badge`, `CodeBlock`, `ActionButton`) lengkap dengan tombol *"Lihat Wire A2UI"*.
   - Antarmuka dipoles mengikuti standar `unslop` dan `ui-skills.com/playbook` (target sentuh >=44px, indikator status non-warna, *skeleton loader*, konfirmasi 2 langkah untuk aksi hapus, dan bahasa Indonesia sehari-hari).

---

## Sumber Dataset Pelatihan (100% Legal: 408 Sampel Modern, 399 Dipakai Training)
Dataset [data/media_dataset.csv](data/media_dataset.csv) dibangun secara terbuka oleh [scripts/build_dataset.py](scripts/build_dataset.py) sebanyak `408` sampel video modern (`>=480p`, tanpa `MPEG4` lama); `399` sampel bersih dipakai pelatihan (`VP9: 137`, `H.264: 103`, `AV1: 81`, `HEVC: 78`) dari tiga sumber nyata:
1. **Internet Archive Public JSON API (`archive.org/metadata/{id}`):** **48 sampel** video modern (`>=480p`, `H.264`/`VP9`).
2. **Wikimedia Commons Public API (`commons.wikimedia.org/w/api.php`):** **160 sampel** video terbuka modern (`VP9`, `AV1`, `H.264`).
3. **Eksperimen *Encoding Sweep* Lokal (`ffmpeg` + `ffprobe`):** **200 sampel terkumpul, 191 dipakai** hasil pengukuran langsung lintas `480p/720p/1080p/2160p` untuk `H.264`, `HEVC (8/10-bit)`, `VP9`, dan **`AV1` (`libaom-av1`)**.

*(Aplikasi tidak pernah melakukan scraping ke situs tracker mana pun.)*

---

## Struktur Proyek

```text
mediaspec-iq/
├── app.py                        # Aplikasi Flask & endpoint REST API
├── config.py                     # Konfigurasi path database, data, & model
├── core/
│   ├── database.py               # Skema SQLite (device_profiles, audit_history, media_benchmarks)
│   ├── parser.py                 # Parser local ffprobe, MediaInfo/.nfo, guessit, anitopy, & JSON ffprobe
│   ├── compatibility.py          # Evaluasi 3 lapis (codec/DV/HDR, subtitle, bandwidth) & ffmpeg builder
│   └── ml_service.py             # Inferensi RandomForest Regresi & K-Means Clustering (.pkl)
├── scripts/
│   └── build_dataset.py          # Pengumpul dataset Internet Archive API + encoding sweep ffmpeg
├── notebooks/
│   └── train_models.ipynb        # Notebook pelatihan & evaluasi model ML (tereksekusi)
├── data/
│   ├── media_dataset.csv         # 408 sampel metadata video modern (399 dipakai training)
│   └── clustered_benchmarks.csv  # Dataset dengan label kluster & koordinat PCA 2D
├── models/
│   ├── size_estimator.pkl        # Model GradientBoostingRegressor terlatih
│   ├── encoding_clusters.pkl     # Pipeline StandardScaler + K-Means + PCA
│   └── model_metrics.json        # Metrik evaluasi nyata (R2, MAE, RMSE, Silhouette)
├── templates/                    # Template Jinja2 (_icons.html, base, index, benchmarks, simulator, history)
├── static/
│   ├── css/style.css             # Minimal tactile skeuomorphism (Light/Dark + 3-state responsive)
│   ├── js/app.js                 # Browser MediaCapabilities scanner, speedtest, clip tester & Chart.js
│   └── samples/                  # Klip uji open-source 3 detik (H.264, HEVC, VP9)
├── tests/
│   └── test_app.py               # Pengujian otomatis parser, compatibility, ML, & Flask routes
├── DESIGN.md                     # Flowchart, arsitektur, wireframe, & prinsip UX
├── .env.example                  # Contoh konfigurasi environment produksi/lokal
├── LICENSE                       # Lisensi MIT
├── requirements.txt
├── README.md
└── README.en.md
```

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

# 4. Jalankan server Flask (mode lokal)
python app.py
```

Akses aplikasi melalui browser di `http://127.0.0.1:5000`.

### Catatan Deployment Server Publik
Untuk *deploy* di server publik (Render / Railway / VPS), gunakan `gunicorn` dan nonaktifkan pemindaian path disk lokal:
```bash
ALLOW_LOCAL_PROBE=0 FLASK_DEBUG=0 gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

---

## Roadmap Pengembangan

- [x] Perumusan konsep 5W+1H, *research gap*, desain Figma, flowchart 3 lapis, & wireframe (`DESIGN.md`)
- [x] Pipeline pengumpulan dataset legal multi-sumber (`scripts/build_dataset.py`: 408 sampel modern, 399 dipakai training)
- [x] Skema database SQLite (`device_profiles`, `audit_history`, `media_benchmarks`)
- [x] Parser `ffprobe` lokal/JSON (Dolby Vision Profile 5/7 FEL/8.1, HDR10, Atmos), MediaInfo/`.nfo`, `guessit`/`anitopy` & evaluasi 3 lapis + Household Matrix
- [x] Pelatihan model ML (`GradientBoostingRegressor` $R^2 = 0.7153$ & `K-Means K=4` Silhouette $= 0.5237$, termasuk `AV1` asli)
- [x] Antarmuka Flask 3 langkah dengan ikon SVG, Browser Auto-Scan, Cloudflare Speedtest nyata, uji klip 3 detik, & Asisten Tanya Cepat Gemini + A2UI
- [x] Pengujian otomatis (`tests/test_app.py`) & pengamanan mode produksi (`ALLOW_LOCAL_PROBE`, `FLASK_DEBUG`)
