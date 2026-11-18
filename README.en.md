# MediaSpec IQ

🌐 **Language:** [Indonesia](README.md) | **English**

**A practical Streamlit web assistant that decodes cryptic video filenames, checks whether a file will play smoothly on your devices, generates exact `ffmpeg` fix commands, and evaluates file-size efficiency with Machine Learning.**

---

## Why Does MediaSpec IQ Exist? (5W + 1H)

### 1. What is MediaSpec IQ? (*What*)
Have you ever seen a video filename packed with cryptic tags like `1080p.HEVC.10bit.DDP5.1.Atmos.mkv`? Or tried playing a video only to find **no sound on your TV**, **constant buffering in your browser**, or **a file taking up way more gigabytes than expected**?

**MediaSpec IQ** is an interactive **Streamlit** web application that translates complex technical video specs into plain, actionable insights before you play, archive, or share your media.

### 2. Why Do You Need It? (*Why*)
Common real-world headaches happen when video specs don't match playback devices:
- **Unexpected Buffering & 100% CPU Spikes:** Playback stuttering isn't always slow Wi-Fi. Often, a Smart TV or browser doesn't support a specific audio/video codec, forcing your PC or media server (Plex/Jellyfin) to convert (*transcode*) the stream live on the fly.
- **Wasting Hours on Unnecessary Re-encoding:** Beginners often re-encode an entire video for hours (degrading picture quality) just because a `.mkv` file won't play on their TV—when all they actually needed was a 10-second container **remux** (`-c copy`) or an audio-only conversion.
- **Hidden Storage Waste:** Without technical context, it's hard to tell if a 4 GB video is reasonable for its duration and resolution, or bloated due to inefficient encoding settings.
- **Existing Tools Are Fragmented:** Filename parsers only run in CLI, device support tables are scattered across docs, and automation stacks like Radarr/Sonarr are overkill if you just want quick answers.

### 3. Who Is It For? (*Who*)
- **Everyday Users & Media Collectors:** Anyone who wants movies, shows, or personal recordings to play reliably on TVs, phones, and laptops.
- **Home Media Server Admins (Plex / Jellyfin / Emby):** Users aiming for *Direct Play* to avoid heavy server CPU transcoding.
- **Video Editors, Creators, & Junior Technicians:** Anyone needing a fast spec audit and ready-to-copy `ffmpeg` commands without memorizing dozens of CLI flags.

### 4. When Should You Use It? (*When*)
- **Before archiving or transferring videos** to a NAS, external drive, or media server.
- **When troubleshooting playback issues** (missing audio, stuttering, unsupported format errors).
- **When planning storage upgrades or codec migrations** (e.g., moving a library from `H.264` to `HEVC` or `AV1`).

### 5. Where Does It Run? (*Where*)
Directly in your **web browser** via **Streamlit**—easy to run locally or deploy to the cloud.

### 6. How Does It Work? (*How*)
1. **Input Media Info:** Paste video filenames, upload a CSV/TXT list, or paste `ffprobe` JSON output to inspect actual stream internals.
2. **Select Target Device:** Choose where the video will be played (*Legacy/Modern Smart TV, Chrome/Safari Browser, Android/iOS, or Home Theater AVR*).
3. **Get Instant Compatibility & Fix Commands:**
   - **Direct Play ✅** — Plays natively with minimal server load.
   - **Audio Transcode ⚠️** — Video is compatible, only audio needs conversion (outputs a fast `-c:v copy` `ffmpeg` command).
   - **Full Video Transcode ❌** — High risk of buffering; recommends exact re-encode settings.
4. **Machine Learning Insights:**
   - **Encoding Profile Clustering (K-Means + 2D PCA):** Groups files into intuitive profiles (*Compact Mobile*, *Balanced Streaming*, *High-Bitrate Archival*, *Legacy Compatible*).
   - **Expected Size Estimator (Regression):** Estimates normal file-size ranges across codecs using duration, resolution, audio format, and content type (Animation vs. Live-Action) to flag bloated or over-compressed files.

---

## Core Features

- **Metadata Parser & `ffprobe` Validator:** Parses filenames automatically (`guessit` & `anitopy`) and cross-checks them against real `ffprobe` JSON stream metadata.
- **Device Compatibility Matrix:** Evaluates *Direct Play* vs *Transcode* risk across common playback targets.
- **Actionable `ffmpeg` Command Generator:** Recommends the least destructive fix (fast remux or audio-only conversion over full video re-encoding).
- **ML Lab (Clustering & Regression):** Visualizes encoding profile clusters and predicts expected cross-codec file sizes.
- **Storage & Bandwidth Simulator:** Projects disk space and bandwidth savings when migrating collections from `H.264` to `HEVC` or `AV1`.

---

## Planned Project Structure

```text
mediaspec-iq/
├── app.py                        # Main Streamlit entry point
├── pages/
│   ├── 1_Analyzer_and_Fixer.py   # Metadata parser, compatibility check & ffmpeg generator
│   ├── 2_Encoding_Clusters.py    # K-Means encoding profile clustering & 2D PCA plot
│   ├── 3_Size_Estimator.py       # Cross-codec size estimation & anomaly detection
│   └── 4_Storage_Simulator.py    # Storage & bandwidth savings simulator
├── utils/
│   ├── parser.py                 # guessit, anitopy & ffprobe JSON validation helpers
│   ├── compatibility.py          # Device compatibility rules & ffmpeg command builder
│   └── ml_models.py              # Trained scikit-learn model loaders & inference
├── notebooks/                    # Data collection, preprocessing, clustering & regression training
├── data/                         # Curated public metadata & ffprobe benchmark datasets
├── models/                       # Serialized trained models (.pkl)
├── requirements.txt
├── .gitignore
├── README.md
└── README.en.md
```

---

## Tech Stack

- **Web & Visualization:** `Streamlit`, `Pandas`, `NumPy`, `Plotly`
- **Parsing & Metadata:** `guessit`, `anitopy`, `ffprobe` JSON schema, public APIs (`TMDB` / `AniList`)
- **Machine Learning:** `scikit-learn`, `joblib`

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

# 4. Start the Streamlit app
streamlit run app.py
```

---

## Roadmap

- [x] Project scope, research gap definition, and repository initialization
- [ ] Curate technical metadata dataset (public video catalogs, `ffprobe` samples, TMDB/AniList duration & category enrichment)
- [ ] Build `guessit` + `anitopy` parser and `ffprobe` JSON validator
- [ ] Implement Device Compatibility Matrix & `ffmpeg` command generator
- [ ] Train & evaluate Regression (size baseline) and K-Means (encoding profile clustering) models
- [ ] Build complete multipage Streamlit interface
