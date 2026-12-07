# MediaSpec IQ

🌐 **Language:** [Indonesia](README.md) | **English** | 📐 [Flowcharts & UI Wireframes (ID)](DESIGN.md) | 🎨 [Figma Design](https://www.figma.com/design/IBsoYiaEgBcSgHA6WqR4xA)

**A Flask-based web application that scans your device's codec capabilities and real internet throughput (Cloudflare Edge), inspects local video files/folders via `ffprobe` or MediaInfo/`.nfo` text (including Dolby Vision, HDR10, Atmos, & Subtitles), flags buffering/transcoding risks, and generates actionable player settings and lightweight `ffmpeg` fix commands.**

---

## Why Does MediaSpec IQ Exist? (5W + 1H)

### 1. What is MediaSpec IQ? (*What*)
Ever stared at a cryptic video filename like `2160p.WEB-DL.DDP5.1.DV.HDR.HEVC.mkv` or a long **MediaInfo / `.nfo`** report? Or played a movie only to get **silent audio on your TV**, **sudden buffering when enabling subtitles**, **purple/washed-out Dolby Vision colors**, or **unexpectedly massive file sizes**?

**MediaSpec IQ** is a **Python (Flask) + SQLite** web app that translates technical video specs into plain language, checks them against your device capabilities and real internet speed, and gives immediate, practical fixes.

### 2. Why Do You Need It? (*Why*)
- **Codec, HDR, & Subtitle Transcoding Triggers:** Legacy Smart TVs and browsers frequently reject `HEVC 10-bit`, **Dolby Vision Profile 5**, `DTS/TrueHD/E-AC-3 Atmos` audio, or **`ASS`/`PGS` subtitles** (which force Plex/Jellyfin servers into heavy CPU *burn-in video transcoding*).
- **Network Bandwidth Bottlenecks:** Even when a file is codec-compatible (*Direct Play*), streaming will still buffer if its bitrate (e.g., 15 Mbps) exceeds your actual internet speed (e.g., 11 Mbps).
- **Wasting Hours on Unnecessary Re-encoding:** Beginners often re-encode an entire video for hours just because `.mkv` won't play on a TV (when a 10-second lossless **remux** `-c copy` or audio-only conversion solves it).
- **Hidden Storage Waste:** With ML models trained on open legal video metadata, you can verify whether a file's size is normal or bloated for its duration, resolution, and codec.

### 3. Who Is It For? (*Who*)
- **Everyday Users & Media Collectors:** Make sure movies, animations, and recordings play smoothly on TVs, phones, and laptops.
- **Home Media Server Admins (Plex / Jellyfin / Emby):** Maximize *Direct Play* (including `ASS`/`PGS` subtitle burn-in, Dolby Vision fallback, and bandwidth checks) to prevent CPU spikes.
- **Video Editors, Creators, & Junior Technicians:** Fast spec audits and copy-paste `ffmpeg` remediation commands.

### 4. When Should You Use It? (*When*)
- **Before archiving or transferring videos** to a NAS, external drive, or media server.
- **When troubleshooting playback issues** (missing audio, purple/washed-out HDR, stuttering streams, subtitle lag).
- **When planning codec migrations** (`H.264` → `HEVC` / `AV1`) to save disk space and bandwidth.

### 5. Where Does It Run? (*Where*)
In any **modern web browser**, powered by a **Flask + SQLite** backend (runs locally as a self-hosted tool for direct `ffprobe` inspection, or deployed to a public server with `ALLOW_LOCAL_PROBE=0`).

### 6. How Does It Work? (*How*)

```mermaid
flowchart LR
    A["1. Media Input<br/>(Local ffprobe, MediaInfo/.nfo,<br/>Filename, or Manual)"] --> B["2. Target Device & Network<br/>(Browser Auto-Scan / SQLite Profile<br/>+ Real Cloudflare Speedtest)"]
    B --> C["3. 3-Layer Analysis Engine<br/>(Codec/DV/HDR + Subtitle + Bandwidth)"]
    C --> D["4a. Dual-Track Advice<br/>(Player Settings + ffmpeg Command)"]
    C --> E["4b. ML Analysis<br/>(RandomForest Regression + K-Means)"]
    D --> F["5. SQLite History & Dashboard<br/>(Saved Audits + Storage Simulator)"]
    E --> F
```

See **[DESIGN.md](DESIGN.md)** for complete user flowcharts, system architecture diagrams, SQLite schema, and UI wireframes.

---

## Core Features

1. **Guided 3-Step Flow + SVG Icon System:** Clear step-by-step workflow (*1. Media Source → 2. Target Device → 3. Diagnosis & Fixes*) with Light Chassis / Dark Rack themes and 3-state responsive reflow (Mobile, Tablet, Desktop).
2. **Local File/Folder `ffprobe` Inspector & Multi-Input:**
   - Probes single files or entire season folders directly with `ffprobe` (detecting **Dolby Vision Profile 5/7 FEL/8.1**, **HDR10**, **Dolby Digital Plus + Atmos**, audio channels, and all subtitle tracks).
   - Also supports **MediaInfo / `.nfo`** text reports, batch filenames (`guessit` & `anitopy`), `ffprobe` JSON, and manual specs.
3. **Browser Auto-Scan + Real Multi-CDN Speedtest + 3-Second Sample Clip Test:**
   - Scans `H.264`, `HEVC`, `VP9`, `AV1`, hardware acceleration, and `HDR` via `navigator.mediaCapabilities` & WebGL.
   - **Real WAN Speedtest (`POST /api/speedtest`):** Measures latency and real download throughput with multi-CDN fallback (**Cloudflare Edge**, **Hetzner CDN**, **OVH Proof**), never localhost loopback.
   - **3-Second Playback Test:** Plays `H.264`, `HEVC`, and `VP9` test clips to measure real `droppedVideoFrames`.
4. **3-Layer Verdict + Household Matrix + Dual-Track Remediation:**
   - Evaluates **Codec/HDR/Audio/DV Profile 7 FEL compatibility**, **Audio+Subtitle cascade burn-in risk (`ASS`/`PGS`)**, and **Bandwidth headroom (1.35×)**.
   - **Household Multi-Device Matrix:** Shows Direct Play / Remux / Transcode verdicts across the scanned browser profile plus all 7 stored device profiles at once.
   - **No-Conversion Path:** Suggests players (`mpv`, `VLC`, `PotPlayer`), HDR tone-mapping, or external `.SRT` subtitles.
   - **File-Fix Path:** Generates the lightest `ffmpeg` command (fast remux `-c copy` + `-tag:v hvc1`, audio-only `-c:v copy -c:a aac`, subtitle stripping `-sn`, and **non-destructive Dual-Audio** keeping the original lossless track plus a compatible `AAC` track).
5. **ML Lab & Storage Simulator (408 Modern Samples Collected; 399 Used for Training):**
   - **Regression (`GradientBoostingRegressor`):** **$R^2 = 0.7153$**, MAE = `2961.12 kbps`, RMSE = `5600.98 kbps` for cross-codec file-size estimation (`H.264`, `HEVC`, `VP9`, and **natively trained `AV1`**) with `source_origin` control.
   - **K-Means Clustering ($K=4$) + 2D PCA:** **Silhouette Score = `0.5237`** for encoding profile segmentation.
6. **Quick Q&A Assistant (Gemini + A2UI Protocol) & UI Craft:**
   - Token-frugal **`gemini-3.5-flash-lite`** assistant rendering declarative **A2UI** cards (`surfaceUpdate` + `beginRendering` over a `Card`/`Column`/`Row`/`Text`/`Badge`/`CodeBlock`/`ActionButton` catalog) with a live Wire JSON inspector.
   - Polished following `unslop` and `ui-skills.com/playbook` (44px touch targets, non-color status indicators, skeleton loaders, two-step delete confirmation, and plain everyday copy).

---

## Open Training Dataset (100% Legal: 408 Modern Samples, 399 Used for Training)
The dataset [data/media_dataset.csv](data/media_dataset.csv) was built by [scripts/build_dataset.py](scripts/build_dataset.py) with `408` modern video samples (`>=480p`, legacy `MPEG4` excluded); `399` clean samples are used for training (`VP9: 137`, `H.264: 103`, `AV1: 81`, `HEVC: 78`) from three real sources:
1. **Internet Archive Public JSON API (`archive.org/metadata/{id}`):** **48 modern samples** (`>=480p`, `H.264`/`VP9`).
2. **Wikimedia Commons Public API (`commons.wikimedia.org/w/api.php`):** **160 modern samples** (`VP9`, `AV1`, `H.264`).
3. **Local `ffmpeg` + `ffprobe` Controlled Encoding Sweep:** **200 samples collected, 191 used** across `480p/720p/1080p/2160p` for `H.264`, `HEVC (8/10-bit)`, `VP9`, and **`AV1` (`libaom-av1`)**.

*(The application never scrapes tracker websites.)*

---

## Running Locally

```bash
git clone https://github.com/alvitodev/mediaspec-iq.git
cd mediaspec-iq
python -m venv venv
# Windows: venv\Scripts\activate | Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Public Server Deployment Note
When deploying to a public server (Render / Railway / VPS), run with `gunicorn` and disable local disk probing:
```bash
ALLOW_LOCAL_PROBE=0 FLASK_DEBUG=0 gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

---

## Roadmap

- [x] 5W+1H concept, research gap analysis, Figma UI, 3-layer flowcharts, and wireframes (`DESIGN.md`)
- [x] Legal multi-source dataset pipeline (`scripts/build_dataset.py`: 408 modern samples collected, 399 used for training)
- [x] SQLite schema (`device_profiles`, `audit_history`, `media_benchmarks`)
- [x] Local/JSON `ffprobe` parser (Dolby Vision Profile 5/7 FEL/8.1, HDR10, Atmos), MediaInfo/`.nfo`, `guessit`/`anitopy` & 3-layer + Household Matrix engine
- [x] ML training (`GradientBoostingRegressor` $R^2 = 0.7153$ & `K-Means K=4` Silhouette $= 0.5237$, with native `AV1`)
- [x] Guided 3-step Flask UI with SVG icons, Browser Auto-Scan, real Cloudflare Speedtest, 3-sec clip tester, & Gemini + A2UI Quick-Q&A Assistant
- [x] Automated test suite (`tests/test_app.py`) & production env guards (`ALLOW_LOCAL_PROBE`, `FLASK_DEBUG`)
