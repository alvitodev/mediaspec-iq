# MediaSpec IQ

🌐 **Language:** [Indonesia](README.md) | **English** | 📐 [Flowcharts & UI Wireframes (ID)](DESIGN.md)

**A Flask-based web application that scans your device's codec capabilities and network throughput, analyzes video specs (MediaInfo / `.nfo` reports, filenames, or `ffprobe` JSON), predicts buffering/transcoding risks across Video, Audio, Subtitles, and Bandwidth, and generates actionable player settings and lightweight `ffmpeg` fix commands.**

---

## Why Does MediaSpec IQ Exist? (5W + 1H)

### 1. What is MediaSpec IQ? (*What*)
Ever stared at a cryptic video filename like `1080p.HEVC.10bit.DDP5.1.Atmos.mkv` or a long **MediaInfo / `.nfo`** report? Or played a movie only to get **silent audio on your TV**, **sudden buffering when enabling subtitles**, or **unexpectedly massive file sizes**?

**MediaSpec IQ** is a **Python (Flask) + SQLite** web app that translates technical video specs into plain language, checks them against your device capabilities and internet speed, and gives immediate, practical fixes.

### 2. Why Do You Need It? (*Why*)
Real-world playback issues come from **four combined factors** that often trip up beginners and server admins alike:
- **Codec & Subtitle Transcoding Triggers:** Legacy Smart TVs and browsers frequently reject `HEVC 10-bit`, `DTS/TrueHD` audio, or even **`ASS`/`PGS` subtitles** (which force Plex/Jellyfin servers into heavy CPU *burn-in video transcoding*).
- **Network Bandwidth Bottlenecks:** Even when a file is codec-compatible (*Direct Play*), streaming will still buffer if its bitrate (e.g., 25 Mbps) exceeds your actual Wi-Fi/internet speed (e.g., 15 Mbps).
- **Wasting Hours on Unnecessary Re-encoding:** Beginners often re-encode an entire video for hours just because `.mkv` won't play on a TV—when a 10-second lossless **remux** (`-c copy`) or audio-only conversion solves it.
- **Hidden Storage Waste:** With ML models trained on open multi-source video metadata, you can verify whether a file's size is normal or bloated for its duration, resolution, and codec.

### 3. Who Is It For? (*Who*)
- **Everyday Users & Media Collectors:** Make sure movies, animations, and recordings play smoothly on TVs, phones, and laptops.
- **Home Media Server Admins (Plex / Jellyfin / Emby):** Maximize *Direct Play* (including `ASS`/`PGS` subtitle burn-in and bandwidth checks) to prevent CPU spikes.
- **Video Editors, Creators, & Junior Technicians:** Fast spec audits and copy-paste `ffmpeg` remediation commands.

### 4. When Should You Use It? (*When*)
- **Before archiving or transferring videos** to a NAS, external drive, or media server.
- **When troubleshooting playback issues** (missing audio, stuttering streams, subtitle lag).
- **When planning codec migrations** (`H.264` → `HEVC` / `AV1`) to save disk space and bandwidth.

### 5. Where Does It Run? (*Where*)
In any **modern web browser**, powered by a **Flask + SQLite** backend (runs locally as a self-hosted tool or deployed to a web server).

### 6. How Does It Work? (*How*)

```mermaid
flowchart LR
    A["1. Device & Network Scan<br/>(MediaCapabilities + Speedtest + Sample Clip)"] --> B["2. Media Input<br/>(MediaInfo/.nfo / Filename / ffprobe)"]
    B --> C["3. 3-Layer Analysis Engine<br/>(Codec + Subtitle ASS/PGS + Bandwidth)"]
    C --> D["4a. Dual-Track Advice<br/>(Player Settings + ffmpeg Command)"]
    C --> E["4b. ML Analysis<br/>(Size Regression + K-Means Profile)"]
    D --> F["5. SQLite History & Dashboard<br/>(Saved Audits + Storage Simulator)"]
    E --> F
```

See **[DESIGN.md](DESIGN.md)** for complete user flowcharts, system architecture diagrams, SQLite schema, and UI wireframes.

---

## Core Features

1. **Zero-Install Device Scanner + Lightweight Speedtest + Live Sample Playback Test:**
   - Scans `H.264`, `HEVC`, `VP9`, `AV1`, hardware acceleration, and `HDR` via `navigator.mediaCapabilities` & WebGL.
   - Measures real-time download throughput (Mbps) to check if your network meets the safe bitrate margin (1.25×–1.5×) for smooth streaming.
   - Plays short 3-second open-source test clips to measure real `droppedVideoFrames` on your device.
2. **Multi-Input Technical Parser (MediaInfo / `.nfo`, Filenames, `ffprobe` JSON, Manual):**
   - Parses standard **MediaInfo** text reports / uploaded **`.nfo`** files (extracting Video, Audio, **Subtitles**, Duration, Size, and Bitrate), batch filenames (`guessit` & `anitopy`), and `ffprobe` JSON.
3. **3-Layer Verdict + Dual-Track Remediation:**
   - Evaluates **Codec compatibility**, **Subtitle burn-in risk (`ASS`/`PGS`)**, and **Bandwidth headroom**.
   - **No-Conversion Path:** Suggests players (`mpv`, `VLC`, `PotPlayer`), OS extensions, external `.SRT` subtitles, or hardware decoding settings.
   - **File-Fix Path:** Generates the lightest `ffmpeg` command (fast remux `-c copy`, audio-only `-c:v copy -c:a aac`, or subtitle stripping).
4. **ML Lab (Multi-Source Legal Dataset):**
   - **Regression Size Estimator:** Flags bloated or over-compressed files across codecs.
   - **K-Means Clustering + 2D PCA:** Groups encoding profiles (*Compact Mobile, Balanced Streaming, High-Bitrate Archival, Legacy Compatible*).
5. **Storage & Bandwidth Simulator + Audit History (SQLite):** Estimates GB/TB and streaming bandwidth saved during codec migrations and logs user audits in SQLite.

---

## Open Multi-Source Training Dataset (100% Legal)
To cover both legacy and modern codecs (`H.264`, `HEVC 10-bit`, `VP9`, `AV1`, 720p–4K), the training dataset combines three open sources:
1. **Internet Archive Public JSON API (`archive.org/metadata/{id}`):** Public-domain/open video metadata with exact duration and file size.
2. **Open Video Compression Research Datasets:** Cross-codec, multi-resolution benchmarks (**YouTube-UGC**, **SEPE-8K-Dataset**, **INRS Audiovisual Quality Dataset**).
3. **Local `ffmpeg`/`ffprobe` Encoding Sweep:** Controlled encoding benchmarks on open-source test clips (**Blender Open Movies / Xiph Derf's Collection**) covering `H.264`, `HEVC 8/10-bit`, `VP9`, `AV1`, and modern audio formats.

*(The application never scrapes tracker websites; MediaInfo/`.nfo` parsing operates strictly on user-supplied text.)*

---

## Planned Project Structure (Flask)

```text
mediaspec-iq/
├── app.py                        # Flask application entry point
├── config.py                     # App & SQLite configuration
├── core/
│   ├── database.py               # SQLite schema (device_profiles, audit_history, benchmarks)
│   ├── parser.py                 # MediaInfo/.nfo, guessit, anitopy & ffprobe JSON validator
│   ├── compatibility.py          # 3-layer evaluation (codec, subtitle, bandwidth) & ffmpeg builder
│   └── ml_service.py             # Trained scikit-learn Regression & K-Means inference
├── scripts/
│   └── build_dataset.py          # Legal multi-source dataset collector & merger
├── notebooks/
│   └── train_models.ipynb        # EDA, K-Means + PCA & Regression model training
├── data/                         # Clean multi-source CSV dataset
├── models/                       # Serialized trained models (.pkl)
├── templates/                    # Jinja2 HTML views
├── static/
│   ├── css/                      # Stylesheets
│   ├── js/                       # MediaCapabilities scanner, speedtest, sample player & Chart.js
│   └── samples/                  # Short 3-second open-source test clips for playback tests
├── DESIGN.md                     # Detailed flowcharts & UI wireframes
├── requirements.txt
├── .gitignore
├── README.md
└── README.en.md
```

---

## Tech Stack

- **Backend & Database:** Python, `Flask`, `Jinja2`, `SQLite`
- **Frontend & Browser Diagnostics:** HTML5, Tailwind CSS (CDN), Vanilla JS, **Media Capabilities API**, `getVideoPlaybackQuality()`, `Chart.js` / `Plotly.js`
- **Metadata Parsing:** **MediaInfo / `.nfo`** text parser, `guessit`, `anitopy`, `ffprobe` JSON schema, `requests`
- **Data Science & ML:** `pandas`, `numpy`, `scikit-learn`, `joblib`

---

## Running Locally

```bash
# 1. Clone the repository
git clone https://github.com/alvitodev/mediaspec-iq.git
cd mediaspec-iq

# 2. Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run Flask server
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Roadmap

- [x] 5W+1H concept, research gap analysis, 3-layer flowcharts, and UI wireframes (`DESIGN.md`)
- [ ] Legal multi-source dataset pipeline (`scripts/build_dataset.py`)
- [ ] SQLite schema (`device_profiles`, `audit_history`, `media_benchmarks`)
- [ ] MediaInfo/`.nfo` parser, `guessit`/`anitopy`, `ffprobe` JSON & 3-layer evaluation engine
- [ ] ML model training (size regression & encoding profile K-Means clustering)
- [ ] Full Flask UI + Browser Auto-Scan + Speedtest + Sample Playback Test
