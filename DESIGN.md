# MediaSpec IQ — Flowchart, Arsitektur & Wireframe UI

Dokumen ini menjelaskan **alur kerja pengguna (_user flow_)**, **arsitektur sistem & pipeline data multi-sumber**, **peta halaman/API Flask**, serta **wireframe UI** untuk seluruh halaman **MediaSpec IQ**.

---

## 1. Flowchart Alur Pengguna (_User Flow_)

```mermaid
flowchart TD
    Start(["User Membuka Web MediaSpec IQ"]) --> Scan["Auto-Scan Perangkat via Browser<br/>(MediaCapabilities API + WebGL + HDR)"]
    Scan --> Speed["Opsional: Uji Speedtest / Bandwidth &<br/>Klip Test Playback (droppedVideoFrames)"]
    Speed --> Target{"Pilih Target Pemutaran"}
    Target -->|"Perangkat Ini"| UseBrowser["Gunakan Profil Hasil Auto-Scan Browser"]
    Target -->|"Perangkat / Platform Lain"| PickProfile["Pilih Profil di SQLite<br/>(Smart TV, Plex/Jellyfin, YouTube, AVR)"]

    UseBrowser --> InputMode{"Pilih Mode Input Media"}
    PickProfile --> InputMode

    InputMode -->|"Mode 1: MediaInfo / File .nfo"| ParseNfo["Parser Teks MediaInfo / .nfo<br/>(Video, Audio, Subtitle ASS/PGS, Bitrate, Durasi)"]
    InputMode -->|"Mode 2: Nama File (1 / Batch)"| ParseName["Parser guessit + anitopy<br/>(Ekstrak Resolusi, Codec, Audio, Container)"]
    InputMode -->|"Mode 3: JSON ffprobe / Manual"| ParseProbe["Parser ffprobe JSON / Form Manual<br/>(Validasi Stream Aktual + Bitrate)"]

    ParseNfo --> Engine["Compatibility, Network & ML Engine (Flask)"]
    ParseName --> Engine
    ParseProbe --> Engine

    Engine --> Verdict{"Evaluasi 3 Lapis:<br/>Codec + Subtitle + Bandwidth"}
    Verdict -->|"Semua Cocok & Bandwidth Cukup"| DP["Status: DIRECT PLAY ✅<br/>Aman diputar langsung tanpa buffering"]
    Verdict -->|"Video Aman, tapi Audio/Container/Sub Bermasalah"| AT["Status: REMUX / AUDIO / SUB FIX ⚠️<br/>Perbaikan ringan tanpa re-encode video"]
    Verdict -->|"Video Codec/Bit-Depth Gagal atau Bitrate > Bandwidth"| VT["Status: FULL TRANSCODE / BUFFERING RISK ❌<br/>Risiko lag tinggi di device atau jaringan"]

    DP --> Advice["Tampilkan Hasil Lengkap:<br/>1. Status Codec + Subtitle (ASS/PGS) + Bandwidth<br/>2. Saran Setting Player / Extension<br/>3. Perintah ffmpeg Siap Copy-Paste<br/>4. Estimasi Ukuran (Regresi) & Kluster (K-Means)"]
    AT --> Advice
    VT --> Advice

    Advice --> Save["Simpan Riwayat ke SQLite (audit_history)"]
    Save --> Next{"Langkah Berikutnya?"}
    Next -->|"Simulasi Migrasi Koleksi"| Sim["Buka Simulator Storage (/simulator)"]
    Next -->|"Lihat Dataset & Kluster ML"| Bench["Buka ML & Benchmark Lab (/benchmarks)"]
    Next -->|"Cek Riwayat & Local Check"| Hist["Buka Riwayat & Sistem Lokal (/history)"]
```

---

## 2. Arsitektur Sistem & Pipeline Data Multi-Sumber

```mermaid
flowchart LR
    subgraph Offline["A. Persiapan Multi-Source Dataset Legal & Training ML"]
        IA["Internet Archive JSON API<br/>(364 Sampel Video Publik Legal)"] --> Merge["scripts/build_dataset.py<br/>(Normalisasi & Gabung Skema)"]
        Sweep["Benchmark Lokal ffmpeg/ffprobe<br/>(48 Sampel: H264/HEVC/VP9)"] --> Merge
        Merge --> CSV["data/media_dataset.csv<br/>(412 Sampel Nyata Terverifikasi)"]
        IA["Internet Archive JSON API<br/>(48 Sampel Video Modern)"] --> Merge["scripts/build_dataset.py<br/>(Normalisasi & Gabung Skema)"]
        WM["Wikimedia Commons API<br/>(160 Sampel VP9/AV1/H264)"] --> Merge
        Sweep["Benchmark Lokal ffmpeg/ffprobe<br/>(200 Sampel: H264/HEVC/VP9/AV1)"] --> Merge
        Merge --> CSV["data/media_dataset.csv<br/>(408 Sampel Modern; 399 dipakai training)"]
        CSV --> NB["notebooks/train_models.ipynb"]
        NB --> Reg["models/size_estimator.pkl<br/>(Regresi Estimasi Ukuran)"]
        NB --> KM["models/encoding_clusters.pkl<br/>(K-Means + PCA 2D)"]
    end

    subgraph Online["B. Aplikasi Web Flask (Runtime)"]
        Browser["Browser User<br/>(MediaCapabilities + Speedtest + Sample Clip)"] <-->|"HTTP / JSON REST API"| Flask["Flask App (app.py)"]
        Flask --> Parser["core/parser.py<br/>(MediaInfo/.nfo, guessit, anitopy, ffprobe)"]
        Flask --> Compat["core/compatibility.py<br/>(Codec + Subtitle + Bandwidth + ffmpeg Builder)"]
        Flask --> ML["core/ml_service.py"]
        Reg --> ML
        KM --> ML
        Flask <--> DB[("SQLite Database<br/>• device_profiles<br/>• audit_history<br/>• media_benchmarks")]
    end
```

---

## 3. Peta Halaman & Endpoint Flask

| Route / Endpoint         |    Tipe     | Fungsi Utama                                                                                                                                                |
| :----------------------- | :---------: | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /`                  | Halaman Web | **Analyzer & Compatibility Checker** (Auto-scan device, speedtest ringan, input `.nfo`/nama file/`ffprobe`, verdict 3 lapis, saran player & `ffmpeg`)       |
| `GET /benchmarks`        | Halaman Web | **Dataset Explorer & ML Lab** (Grafik multi-source dataset, scatter plot PCA K-Means, kalkulator Regresi lintas _codec_)                                    |
| `GET /simulator`         | Halaman Web | **Storage & Migration Simulator** (Simulasi penghematan ruang & _bandwidth_ saat migrasi `H.264` → `HEVC`/`AV1`)                                            |
| `GET /history`           | Halaman Web | **Audit History & Local System Check** (Riwayat dari SQLite + cek `ffmpeg`/`ffprobe` lokal saat _self-hosted_)                                              |
| `POST /api/analyze`      |  REST API   | Parse input (`local_file` ffprobe, `.nfo`/MediaInfo, batch nama file, JSON `ffprobe`), cek codec/HDR + subtitle + bandwidth, inferensi ML, simpan ke SQLite |
| `POST /api/speedtest`    |  REST API   | Uji kecepatan internet nyata ke Cloudflare Edge (`speed.cloudflare.com`, mengukur throughput Mbps dan latensi ms)                                           |
| `POST /api/predict-size` |  REST API   | Inferensi cepat model Regresi untuk kalkulator estimasi ukuran lintas _codec_                                                                               |
| `GET /api/profiles`      |  REST API   | Mengambil daftar profil perangkat dari tabel SQLite `device_profiles`                                                                                       |
| `GET /api/local-check`   |  REST API   | Cek status OS & ketersediaan `ffmpeg`/`ffprobe` lokal (mode _self-hosted_)                                                                                  |

---

## 4. Wireframe UI (Gambaran Tampilan 4 Halaman)

### Halaman 1 — `/` (Media Analyzer, Speedtest & Compatibility Checker)

```text
+---------------------------------------------------------------------------------+
| [MediaSpec IQ]     [Analyzer*]  [ML & Benchmarks]  [Simulator]  [Riwayat]       |
+---------------------------------------------------------------------------------+
|  BAR AUTO-SCAN PERANGKAT & JARINGAN                                             |
|  💻 Chrome / Windows • GPU: RTX/Intel • Layar: 1920x1080 • Jaringan: 24.5 Mbps  |
|  [H.264: HW ✅] [HEVC: HW ✅] [VP9: HW ✅] [AV1: SW ⚠️] [HDR: Tidak ❌]         |
|  [ ⚡ Uji Speedtest ]  [ ▶ Tes Klip Codec (Dropped Frames) ]                    |
|  Target Cek: [ v Perangkat Ini (Auto-Scan) | Smart TV 2018 | Plex Web | YT ]    |
+---------------------------------------------------------------------------------+
|  INPUT MEDIA                                                                    |
|  (•) Paste MediaInfo / .nfo   ( ) Nama File / Batch   ( ) ffprobe JSON / Manual |
|  +---------------------------------------------------------------------------+  |
|  | Tempel teks MediaInfo / unggah file .nfo di sini:                         |  |
|  | General: Format Matroska, File size 3.20 GiB, Duration 1h 45min           |  |
|  | Video  : HEVC 10 bits, 1920x1080, 3 850 kb/s                              |  |
|  | Audio  : DTS-HD MA 6 channels (5.1)                                       |  |
|  | Text   : PGS (Blu-ray image subtitle)                                     |  |
|  +---------------------------------------------------------------------------+  |
|  [ 📂 Upload .nfo / .txt ]  Bandwidth Manual (opsional): [ 24.5 Mbps ]          |
|                                                         [ 🔍 Analisis Sekarang ]|
+---------------------------------------------------------------------------------+
|  HASIL DIAGNOSA 3 LAPIS (CODEC + SUBTITLE + BANDWIDTH)                          |
|  +-----------------------------------+  +------------------------------------+  |
|  | STATUS: AUDIO & SUBTITLE FIX ⚠️   |  | ANALISIS JARINGAN & ML             |  |
|  | Video    : HEVC 10-bit (Cocok ✅) |  | Bitrate Video : 4.2 Mbps           |  |
|  | Audio    : DTS-HD 5.1 (Gagal ❌)  |  | Bandwidth Kamu: 24.5 Mbps (Aman ✅)|  |
|  | Subtitle : PGS (Burn-in Risk ⚠️)  |  | Kluster ML    : Balanced Archival  |  |
|  | Wadah    : MKV (Perlu Remux ⚠️)   |  | Ukuran Wajar  : 2.1 - 3.0 GiB      |  |
|  | Skor Kecocokan: 68 / 100          |  | Indeks Ukuran : Sedikit Tinggi ⚠️  |  |
|  +-----------------------------------+  +------------------------------------+  |
|                                                                                 |
|  SOLUSI REKOMENDASI (Pilih salah satu jalur):                                   |
|  [Jalur A: Tanpa Konversi (Setting Player / Perangkat)]                         |
|   • Putar lokal pakai mpv / VLC / PotPlayer (mendukung MKV, DTS & PGS native).  |
|   • Untuk TV/Plex: gunakan subtitle eksternal berformat .SRT agar tidak memicu  |
|     video burn-in transcoding.                                                  |
|                                                                                 |
|  [Jalur B: Perbaikan File Tercepat (Video tidak di-encode ulang — ~15 detik)]   |
|   $ ffmpeg -i "input.mkv" -c:v copy -c:a aac -b:a 256k -sn "output_fixed.mp4"   |
|                                                                [ 📋 Salin Cmd ] |
+---------------------------------------------------------------------------------+
```

---

### Halaman 2 — `/benchmarks` (ML Lab & Multi-Source Dataset Explorer)

```text
+---------------------------------------------------------------------------------+
| [MediaSpec IQ]     [Analyzer]  [ML & Benchmarks*]  [Simulator]  [Riwayat]       |
+---------------------------------------------------------------------------------+
|  RINGKASAN MULTI-SOURCE DATASET (Internet Archive + Riset Terbuka + Sweep)      |
|  [ Total Sampel: 950 ]  [ Codec: H264/HEVC/VP9/AV1 ]  [ Skor R² Regresi: 0.86 ] |
+---------------------------------------------------------------------------------+
|  +-----------------------------------+  +------------------------------------+  |
|  | K-MEANS CLUSTERING (PCA 2D)       |  | DISTRIBUSI CODEC & RESOLUSI        |  |
|  |      o  o   *  *                  |  |  H.264  ████████████ 42%           |  |
|  |    o  o      *   +  +             |  |  HEVC   ████████ 28%               |  |
|  |        x  x       +  +            |  |  VP9    █████ 17%                  |  |
|  |  o Compact  * Balanced  + Archive |  |  AV1    ████ 13%                   |  |
|  +-----------------------------------+  +------------------------------------+  |
+---------------------------------------------------------------------------------+
|  KALKULATOR ESTIMASI UKURAN & BITRATE LINTAS CODEC (Model Regresi)              |
|  Durasi: [ 60 mnt ]  Resolusi: [ 1080p v ]  Tipe: [ Animasi v ]  Audio: [AAC v] |
|  Hasil Prediksi:                                                                |
|  • H.264 : ~1,450 MB (3.2 Mbps) | • HEVC : ~820 MB (1.8 Mbps) | • AV1 : ~640 MB |
+---------------------------------------------------------------------------------+
```

---

### Halaman 3 — `/simulator` (Storage & Bandwidth Migration Simulator)

```text
+---------------------------------------------------------------------------------+
| [MediaSpec IQ]     [Analyzer]  [ML & Benchmarks]  [Simulator*]  [Riwayat]       |
+---------------------------------------------------------------------------------+
|  SIMULATOR MIGRASI KOLEKSI VIDEO                                                |
|  Jumlah Video: [ 100 ]   Rata-rata Durasi: [ 45 mnt ]   Resolusi: [ 1080p v ]   |
|  Codec Asal: [ H.264 v ]  --->  Target Codec: [ HEVC (x265) v ]                 |
+---------------------------------------------------------------------------------+
|  PROYEKSI PENGHEMATAN STORAGE & BANDWIDTH                                       |
|  [ Saat Ini: 112 GB ]   [ Setelah Migrasi: 64 GB ]   [ Hemat: 48 GB (-43%) ✅ ] |
|  [ Kebutuhan Bandwidth Streaming Turun: 3.5 Mbps ---> 2.0 Mbps ]                |
|                                                                                 |
|  Bar Perbandingan Storage (Chart.js) + Peringatan Kompatibilitas Target:        |
|  ⚠️ Catatan: Migrasi ke HEVC 10-bit menghemat ~43% storage & kuota streaming,   |
|     namun Smart TV keluaran <2017 kemungkinan memerlukan transcoding.           |
+---------------------------------------------------------------------------------+
```

---

### Halaman 4 — `/history` (Riwayat Audit & Local System Check)

```text
+---------------------------------------------------------------------------------+
| [MediaSpec IQ]     [Analyzer]  [ML & Benchmarks]  [Simulator]  [Riwayat*]       |
+---------------------------------------------------------------------------------+
|  LOCAL SYSTEM CHECK (Hanya aktif saat dijalankan di lokal / self-hosted)        |
|  OS: Windows 11  |  Python: 3.12  |  ffmpeg: Terpasang ✅  |  ffprobe: ✅       |
+---------------------------------------------------------------------------------+
|  RIWAYAT AUDIT TERSIMPAN (SQLite)                [ Filter: Semua v ] [ Cari... ]|
|  +----------------------+--------------+----------------------+---------------+ |
|  | Nama File / Sumber   | Target       | Status               | Waktu         | |
|  +----------------------+--------------+----------------------+---------------+ |
|  | Doc_HEVC.nfo         | Smart TV     | Audio & Sub Fix ⚠️   | 30 Nov, 01:40 | |
|  | Clip_1080p_H264.mp4  | Chrome Web   | Direct Play ✅       | 30 Nov, 01:35 | |
|  +----------------------+--------------+----------------------+---------------+ |
+---------------------------------------------------------------------------------+
```

---

## 5. Ringkasan Skema Database SQLite (`mediaspec.db`)

1. **`device_profiles`**: Menyimpan aturan dukungan _container_, _video codec_, _bit-depth_, _audio codec_, _subtitle format_ (`SRT`/`ASS`/`PGS`), dan _HDR_ untuk tiap target perangkat/platform.
2. **`audit_history`**: Menyimpan riwayat setiap pengecekan user (mode input, hasil parse, target device, status kompatibilitas 3 lapis, skor, kecepatan jaringan `Mbps`, perintah `ffmpeg` yang disarankan, dan timestamp).
3. **`media_benchmarks`**: Menyimpan salinan multi-source dataset bersih agar halaman `/benchmarks` cepat diakses dan bisa difilter langsung lewat SQL.

---

## 6. Desain UI Figma & Design System Tokens (Minimal Tactile Skeuomorphism)

- **File Desain Figma:** https://www.figma.com/design/IBsoYiaEgBcSgHA6WqR4xA
- **Arah Visual:** Minimal tactile skeuomorphism (terinspirasi instrumen studio dan perangkat keras audio-video: panel terangkat tipis dengan bevel 1px, area input cekung, readout OLED gelap, dan satu warna aksen tombol).
- **Dials:** `ENERGY 2 / RHYTHM 2 / MOTION 1` (animasi hanya untuk umpan balik tekan tombol dan hover).

### Prinsip UX & Responsivitas (Mengacu `roadmap.sh/ux-design`)

- **Visual Hierarchy & Guided 3-Step Flow:** Halaman utama dipecah menjadi 3 langkah bernomor (`1. Masukkan Sumber Media` -> `2. Pilih Perangkat Tujuan` -> `3. Hasil Diagnosa & Solusi`) agar pengguna langsung terarah tanpa dibanjiri kontrol teknis sekaligus.
- **Hick's Law & Progressive Disclosure:** Pilihan target perangkat disajikan sebagai kartu visual berikon SVG, sementara _Speedtest Cloudflare_, diagnostik _codec_ browser, dan rincian _Machine Learning_ ditempatkan di dalam panel `<details>` yang bisa dibuka sesuai kebutuhan.
- **3-State Responsive Reflow:** Tata letak dirancang _mobile-first_ dengan 3 kondisi nyata (`<640px` 1 kolom + drawer menu, `640px-1023px` tablet 2 kolom, `>=1024px` desktop 3-4 kolom) serta tipografi fluid `clamp()` dan target sentuh minimum 44x44px.

- **Palet Warna (Light Chassis & Dark Rack):** Kanvas `#E8E6E1` dengan panel `#F4F3EF` (dan mode gelap `#16181B` / `#202327`) dipilih agar teks teknis panjang nyaman dibaca tanpa silau, sementara satu warna aksen `#C2410C` hanya dipakai pada tombol aksi utama agar fokus pengguna langsung tertuju ke tombol analisis.
- **Tipografi (`IBM Plex Sans` & `IBM Plex Mono`):** `IBM Plex Sans` dipilih karena karakternya tegas untuk antarmuka teknis, sedangkan `IBM Plex Mono` hanya dipakai untuk angka telemetri, bitrate, codec, dan perintah `ffmpeg` agar sejajar vertikal dan mudah disalin.
- **Komponen & Tata Letak:** Menggunakan kartu bertingkat (_raised deck_) dan wadah cekung (_recessed well_) untuk memisahkan area input dari area hasil diagnosa, tanpa gradien dekoratif, tanpa emoji, dan seluruh metrik status selalu disertai label teks eksplisit.
