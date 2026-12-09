(() => {
  // 1. Theme Toggle (Light Chassis / Dark Rack)
  const themeBtn = document.getElementById("theme-toggle-btn");
  const themeLabel = document.getElementById("theme-label-text");
  const rootEl = document.documentElement;
  const applyTheme = (mode) => {
    rootEl.setAttribute("data-theme", mode);
    localStorage.setItem("mediaspec_theme", mode);
    if (themeBtn) {
      if (themeLabel) themeLabel.textContent = mode === "dark" ? "Mode Terang" : "Mode Gelap";
      themeBtn.setAttribute("aria-pressed", mode === "dark" ? "true" : "false");
    }
  };
  applyTheme(localStorage.getItem("mediaspec_theme") || "light");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const next = rootEl.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
    });
  }

  // Mobile Nav Toggle
  const mobileBtn = document.getElementById("mobile-menu-btn");
  const primaryNav = document.getElementById("primary-nav");
  if (mobileBtn && primaryNav) {
    mobileBtn.addEventListener("click", () => {
      const open = primaryNav.classList.toggle("is-open");
      mobileBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // 2. Analyzer Page Logic
  const deviceSummary = document.getElementById("device-summary");
  const codecChipRow = document.getElementById("codec-chip-row");
  const compactBadge = document.getElementById("telemetry-compact-badge");
  let liveBrowserCaps = { userAgent: navigator.userAgent, h264: {}, hevc: {}, vp9: {}, av1: {}, hdr: false, audio: {} };
  let measuredMbps = null;

  async function scanBrowserCapabilities() {
    if (!deviceSummary || !codecChipRow) return;
    let gpuName = "GPU Standar";
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl") || canvas.getContext("experimental-webgl");
      if (gl) {
        const dbg = gl.getExtension("WEBGL_debug_renderer_info");
        if (dbg) {
          const rawGpu = gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || "";
          const cleaned = rawGpu
            .replace(/^ANGLE\s*\([^,]+,\s*/i, "")
            .replace(/\s*\(0x[0-9a-fA-F]+\).*$/, "")
            .replace(/\s*Direct3D.*$/i, "")
            .replace(/\)+$/, "")
            .trim();
          if (cleaned) gpuName = cleaned;
        }
      }
    } catch (_) {}

    const checkVideo = async (contentType) => {
      if (!navigator.mediaCapabilities?.decodingInfo) return { supported: false, powerEfficient: false };
      try {
        return await navigator.mediaCapabilities.decodingInfo({
          type: "file",
          video: { contentType, width: 1920, height: 1080, bitrate: 4000000, framerate: 30 },
        });
      } catch (_) {
        return { supported: false, powerEfficient: false };
      }
    };

    const [h264, hevc8, hevc10, vp9, av1] = await Promise.all([
      checkVideo('video/mp4; codecs="avc1.640028"'),
      checkVideo('video/mp4; codecs="hvc1.1.6.L120.90"'),
      checkVideo('video/mp4; codecs="hev1.2.4.L120.90"'),
      checkVideo('video/webm; codecs="vp09.00.41.08"'),
      checkVideo('video/mp4; codecs="av01.0.08M.08"'),
    ]);

    const hdrSupport = window.matchMedia && window.matchMedia("(dynamic-range: high)").matches;
    const audioTest = document.createElement("audio");
    const audioCaps = {
      opus: Boolean(audioTest.canPlayType('audio/ogg; codecs="opus"')),
      flac: Boolean(audioTest.canPlayType("audio/flac")),
      vorbis: Boolean(audioTest.canPlayType('audio/ogg; codecs="vorbis"')),
      ac3: Boolean(audioTest.canPlayType('audio/mp4; codecs="ac-3"')),
      eac3: Boolean(audioTest.canPlayType('audio/mp4; codecs="ec-3"')),
    };

    liveBrowserCaps = {
      userAgent: navigator.userAgent,
      h264: { supported: h264.supported, powerEfficient: h264.powerEfficient },
      hevc: { supported: hevc8.supported || hevc10.supported, tenBit: hevc10.supported, powerEfficient: hevc8.powerEfficient || hevc10.powerEfficient },
      vp9: { supported: vp9.supported, powerEfficient: vp9.powerEfficient },
      av1: { supported: av1.supported, powerEfficient: av1.powerEfficient },
      hdr: hdrSupport,
      audio: audioCaps,
    };

    const netText = measuredMbps ? `${measuredMbps.toFixed(2)} Mbps` : "Belum diuji";
    deviceSummary.textContent = `Layar: ${window.screen.width}x${window.screen.height} | GPU: ${gpuName} | Jaringan: ${netText}`;
    if (compactBadge) compactBadge.textContent = `Jaringan: ${netText}`;

    const mkChip = (label, res) => {
      if (!res.supported) return `<span class="status-chip status-fail">${label}: Tidak didukung</span>`;
      if (res.powerEfficient) return `<span class="status-chip status-pass">${label}: HW decode</span>`;
      return `<span class="status-chip status-warn">${label}: SW decode</span>`;
    };
    codecChipRow.innerHTML = [
      mkChip("H.264", h264),
      mkChip("HEVC", liveBrowserCaps.hevc),
      mkChip("VP9", vp9),
      mkChip("AV1", av1),
      hdrSupport
        ? '<span class="status-chip status-pass">HDR: Didukung</span>'
        : '<span class="status-chip status-warn">HDR: SDR saja</span>',
    ].join("");
  }

  scanBrowserCapabilities();

  // Real WAN Speedtest (Cloudflare Edge)
  const speedBtn = document.getElementById("run-speedtest-btn");
  const bwInput = document.getElementById("bandwidth-input");
  const speedNote = document.getElementById("speedtest-status-note");
  if (speedBtn) {
    speedBtn.addEventListener("click", async () => {
      speedBtn.disabled = true;
      const origHtml = speedBtn.innerHTML;
      speedBtn.textContent = "Mengukur ke Cloudflare...";
      if (speedNote) speedNote.textContent = "Mengunduh sampel 3 MB dari Cloudflare Edge...";
      try {
        const resp = await fetch("/api/speedtest", { method: "POST" });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Gagal menguji koneksi.");
        measuredMbps = Number(data.download_mbps);
        if (bwInput) bwInput.value = measuredMbps.toFixed(1);
        if (speedNote) {
          speedNote.textContent = `Hasil nyata (${data.provider}): ${data.download_mbps} Mbps | Latensi: ${data.latency_ms} ms`;
        }
        await scanBrowserCapabilities();
      } catch (err) {
        if (speedNote) speedNote.textContent = err.message;
      } finally {
        speedBtn.disabled = false;
        speedBtn.innerHTML = origHtml;
      }
    });
  }

  // 3-Second Sample Playback Test Modal
  const clipModal = document.getElementById("clip-modal");
  const openClipBtn = document.getElementById("open-clip-test-btn");
  const closeClipBtn = document.getElementById("close-clip-modal-btn");
  const sampleVideo = document.getElementById("sample-test-video");
  const clipOut = document.getElementById("clip-telemetry-out");

  if (clipModal && openClipBtn && closeClipBtn && sampleVideo) {
    const closeClipModal = () => {
      sampleVideo.pause();
      clipModal.classList.add("hidden");
      openClipBtn.focus();
    };
    openClipBtn.addEventListener("click", () => {
      clipModal.classList.remove("hidden");
      closeClipBtn.focus();
    });
    closeClipBtn.addEventListener("click", closeClipModal);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !clipModal.classList.contains("hidden")) closeClipModal();
    });

    document.querySelectorAll(".clip-select-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const src = btn.getAttribute("data-src");
        const label = btn.getAttribute("data-label");
        clipOut.textContent = `Memuat dan memutar klip ${label}...`;
        sampleVideo.src = src;
        sampleVideo.currentTime = 0;
        sampleVideo.play().catch((e) => {
          clipOut.textContent = `Gagal memutar ${label} di browser ini: ${e.message}`;
        });
        sampleVideo.onended = () => {
          const q = sampleVideo.getVideoPlaybackQuality ? sampleVideo.getVideoPlaybackQuality() : null;
          if (q) {
            clipOut.textContent = `Hasil ${label} -> Total Frame: ${q.totalVideoFrames} | Dropped Frames: ${q.droppedVideoFrames} | Status: ${q.droppedVideoFrames <= 2 ? "Lancar" : "Terdeteksi Frame Drop"}`;
          } else {
            clipOut.textContent = `Klip ${label} selesai diputar tanpa error.`;
          }
        };
      });
    });
  }

  // Device Cards Selection (Step 2)
  const targetProfileInput = document.getElementById("target-profile-value");
  document.querySelectorAll(".device-card[data-profile]").forEach((card) => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".device-card[data-profile]").forEach((c) => c.setAttribute("aria-pressed", "false"));
      card.setAttribute("aria-pressed", "true");
      if (targetProfileInput) targetProfileInput.value = card.getAttribute("data-profile");
    });
  });

  // Input Mode Tabs (Step 1)
  let currentMode = "local_file";
  const localPanel = document.getElementById("local-path-panel");
  const textPanel = document.getElementById("text-input-panel");
  const manualPanel = document.getElementById("manual-input-panel");
  const localPathInput = document.getElementById("local-path-input");
  const textArea = document.getElementById("media-text-input");
  const inputLabel = document.getElementById("media-input-label");
  const nfoUpload = document.getElementById("nfo-file-input");
  const fillSampleBtn = document.getElementById("fill-sample-btn");
  const fillLocalSampleBtn = document.getElementById("fill-local-sample-btn");

  const modeMeta = {
    mediainfo: "Tempel laporan teks MediaInfo atau unggah berkas .nfo dari komputermu:",
    filename: "Masukkan 1 atau beberapa nama berkas video (1 baris = 1 berkas untuk dibanding):",
    ffprobe: "Tempel output JSON dari perintah ffprobe -v quiet -print_format json -show_format -show_streams:",
  };

  document.querySelectorAll(".tab-btn[data-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMode = btn.getAttribute("data-mode");
      document.querySelectorAll(".tab-btn[data-mode]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      localPanel.classList.toggle("hidden", currentMode !== "local_file");
      manualPanel.classList.toggle("hidden", currentMode !== "manual");
      const showText = currentMode === "mediainfo" || currentMode === "filename" || currentMode === "ffprobe";
      textPanel.classList.toggle("hidden", !showText);
      if (showText && inputLabel) inputLabel.textContent = modeMeta[currentMode] || "";
    });
  });

  if (fillLocalSampleBtn && localPathInput) {
    fillLocalSampleBtn.addEventListener("click", () => {
      localPathInput.value = "static/samples/sample_hevc.mp4";
    });
  }

  if (nfoUpload && textArea) {
    nfoUpload.addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        textArea.value = String(reader.result || "");
      };
      reader.readAsText(file);
    });
  }

  if (fillSampleBtn && textArea) {
    fillSampleBtn.addEventListener("click", () => {
      if (currentMode === "filename") {
        textArea.value = [
          "Open.Documentary.2024.1080p.BluRay.HEVC.10bit.DTS-HD.mkv",
          "Open.Documentary.2024.1080p.WEB-DL.H264.AAC.mp4",
          "Open.Documentary.2024.2160p.UHD.AV1.10bit.Opus.webm",
        ].join("\n");
      } else {
        textArea.value = [
          "General",
          "Complete name : Open_Documentary_1080p.mkv",
          "Format : Matroska",
          "File size : 3.20 GiB",
          "Duration : 1 h 45 min",
          "",
          "Video",
          "Format : HEVC",
          "Bit depth : 10 bits",
          "Width : 1 920 pixels",
          "Height : 1 080 pixels",
          "Bit rate : 3 850 kb/s",
          "",
          "Audio",
          "Format : DTS-HD MA",
          "Channel(s) : 6 channels",
          "",
          "Text",
          "Format : PGS",
        ].join("\n");
      }
    });
  }

  // Render single analysis item into Step 3 detail view
  const renderItemDetail = (item) => {
    const sp = item.spec;
    const ev = item.evaluation;
    const ml = item.ml;

    const cls = ev.verdict_code === "DIRECT_PLAY" ? "status-pass" : ev.verdict_code === "LIGHT_FIX" ? "status-warn" : "status-fail";
    const callout = document.getElementById("verdict-callout-box");
    if (callout) {
      callout.classList.remove("is-pass", "is-warn", "is-fail");
      callout.classList.add(ev.verdict_code === "DIRECT_PLAY" ? "is-pass" : ev.verdict_code === "LIGHT_FIX" ? "is-warn" : "is-fail");
    }
    document.getElementById("verdict-badge-wrap").innerHTML = `<span class="status-chip ${cls}">${esc(ev.verdict_label)}</span>`;
    document.getElementById("verdict-headline").textContent = `${sp.title} pada ${item.profile}`;
    const plainEl = document.getElementById("verdict-plain-summary");
    if (plainEl) plainEl.textContent = ev.plain_summary || "";
    document.getElementById("score-text").textContent = `${ev.compat_score}`;

    const quickTipText = document.getElementById("quick-tip-text");
    if (quickTipText) {
      quickTipText.textContent = ev.player_tips?.[0] || "Cek opsi perbaikan di bawah untuk solusi tercepat.";
    }

    const chip = (ok, yesTxt, noTxt) =>
      `<span class="status-chip ${ok ? "status-pass" : "status-fail"}">${ok ? yesTxt : noTxt}</span>`;

    document.getElementById("tile-video-val").textContent = `${sp.video_codec} ${sp.bit_depth}-bit (${sp.resolution_label}, ${sp.hdr_format || "SDR"})`;
    document.getElementById("tile-video-chip").innerHTML = chip(ev.checks.video_ok && ev.checks.hdr_ok, "Cocok", !ev.checks.video_ok ? "Tidak cocok" : "Warna pucat");

    document.getElementById("tile-audio-val").textContent = `${sp.audio_profile || sp.audio_codec} (${sp.audio_channels || "2.0"})`;
    document.getElementById("tile-audio-chip").innerHTML = chip(ev.checks.audio_ok, "Cocok", "Perlu ubah suara");

    const subText = sp.subtitle_tracks?.length ? sp.subtitle_tracks.join(", ") : sp.subtitle_format;
    document.getElementById("tile-sub-val").textContent = `Sub: ${subText} | .${sp.container}`;
    document.getElementById("tile-sub-chip").innerHTML = chip(ev.checks.subtitle_ok && ev.checks.container_ok, "Aman", "Perlu disesuaikan");

    const bwText = ev.video_mbps ? `${ev.video_mbps} Mbps` : "Perkiraan ML";
    document.getElementById("tile-net-val").textContent = `${bwText} (butuh ${ev.required_mbps || "-"} Mbps)`;
    const netChipEl = document.getElementById("tile-net-chip");
    if (!ev.checks.bandwidth_tested) {
      netChipEl.innerHTML = '<span class="status-chip status-neutral">Belum diuji</span>';
    } else {
      netChipEl.innerHTML = chip(ev.checks.bandwidth_ok, "Cukup", "Berisiko macet");
    }

    window.__lastAnalysisContext = `${sp.title} (${sp.resolution_label}, ${sp.video_codec} ${sp.bit_depth}-bit, ${sp.audio_codec}, sub ${sp.subtitle_format}, .${sp.container}) pada ${item.profile}: ${ev.verdict_label} (${ev.compat_score}/100).`;
    const ctxDetail = document.getElementById("a2ui-context-detail");
    if (ctxDetail) ctxDetail.textContent = window.__lastAnalysisContext;

    const issuesUl = document.getElementById("verdict-issues");
    issuesUl.innerHTML = ev.issues.length
      ? ev.issues.map((i) => `<li>${esc(i)}</li>`).join("")
      : "<li>Tidak ada masalah. File langsung cocok untuk perangkat ini.</li>";

    const mlCls =
      ml.efficiency_code === "normal"
        ? "status-pass"
        : ml.efficiency_code === "high" || ml.efficiency_code === "low"
        ? "status-warn"
        : "status-neutral";
    document.getElementById("ml-badge-wrap").innerHTML = `<span class="status-chip ${mlCls}">${esc(ml.efficiency_label)}</span>`;
    document.getElementById("ml-details").textContent = [
      `Kategori Video : ${ml.cluster_label || "N/A"}`,
      `Kecepatan Data : ${ev.video_mbps ? ev.video_mbps + " Mbps" : "Perkiraan ML: " + ((ml.predicted_bitrate_kbps || 0) / 1000).toFixed(2) + " Mbps"}`,
      `Ukuran File    : ${sp.size_mb ? sp.size_mb + " MB" : "Tidak diisi"}`,
      `Perkiraan Wajar: ${ml.expected_range_mb ? ml.expected_range_mb[0] + " - " + ml.expected_range_mb[1] + " MB" : "Isi durasi untuk melihat perkiraan ukuran"}`,
    ].join("\n");
    document.getElementById("bandwidth-summary").textContent = ev.bandwidth_note;

    document.getElementById("player-tips-list").innerHTML = ev.player_tips.map((t) => `<li>${esc(t)}</li>`).join("");
    document.getElementById("ffmpeg-reason").textContent = ev.ffmpeg_reason;
    document.getElementById("ffmpeg-cmd-box").textContent = ev.ffmpeg_command;

    const dualWrap = document.getElementById("dual-audio-wrap");
    const dualBox = document.getElementById("ffmpeg-dual-audio-box");
    if (dualWrap && dualBox) {
      if (ev.ffmpeg_dual_audio_command) {
        dualBox.textContent = ev.ffmpeg_dual_audio_command;
        dualWrap.classList.remove("hidden");
      } else {
        dualWrap.classList.add("hidden");
      }
    }
  };

  // Run Analysis
  const analyzeBtn = document.getElementById("analyze-btn");
  const stateEmpty = document.getElementById("analyzer-state-empty");
  const stateLoading = document.getElementById("analyzer-state-loading");
  const stateError = document.getElementById("analyzer-state-error");
  const resultsTop = document.getElementById("analyzer-results-top");
  const resultsBottom = document.getElementById("analyzer-results-bottom");
  const checklistCard = document.getElementById("analyzer-checklist-card");
  const quickNoConvertCard = document.getElementById("quick-no-convert-tip");

  if (analyzeBtn) {
    analyzeBtn.addEventListener("click", async () => {
      stateEmpty.classList.add("hidden");
      stateError.classList.add("hidden");
      resultsTop.classList.add("hidden");
      resultsBottom.classList.add("hidden");
      if (quickNoConvertCard) quickNoConvertCard.classList.add("hidden");
      stateLoading.classList.remove("hidden");
      analyzeBtn.disabled = true;

      const body = {
        mode: currentMode,
        target_profile: targetProfileInput ? targetProfileInput.value : "browser_auto",
        bandwidth_mbps: bwInput ? bwInput.value || null : null,
        browser_caps: liveBrowserCaps,
      };
      if (currentMode === "local_file") {
        body.content = localPathInput ? localPathInput.value : "";
      } else if (currentMode === "manual") {
        body.title = document.getElementById("man-title").value;
        body.resolution_label = document.getElementById("man-res").value;
        body.video_codec = document.getElementById("man-vcodec").value;
        body.bit_depth = document.getElementById("man-bdepth").value;
        body.audio_codec = document.getElementById("man-acodec").value;
        body.subtitle_format = document.getElementById("man-sub").value;
        body.container = document.getElementById("man-container").value;
        body.duration_min = document.getElementById("man-dur").value;
        body.size_mb = document.getElementById("man-size").value;
      } else {
        body.content = textArea.value;
      }

      try {
        const resp = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "Terjadi kesalahan saat menganalisis.");

        renderItemDetail(data.primary);

        const hhDeck = document.getElementById("household-matrix-deck");
        const hhBody = document.getElementById("household-matrix-body");
        if (hhDeck && hhBody && Array.isArray(data.household_matrix)) {
          hhDeck.classList.remove("hidden");
          hhBody.innerHTML = data.household_matrix
            .map((row) => {
              const rCls = row.verdict_code === "DIRECT_PLAY" ? "status-pass" : row.verdict_code === "LIGHT_FIX" ? "status-warn" : "status-fail";
              return `<tr>
                <td style="font-weight:600;">${esc(row.profile_name)}</td>
                <td><span class="status-chip ${rCls}">${esc(row.verdict_label)}</span></td>
                <td class="mono">${row.compat_score}</td>
                <td>${esc(row.main_issue)}</td>
              </tr>`;
            })
            .join("");
        }

        const batchDeck = document.getElementById("batch-table-deck");
        const batchBody = document.getElementById("batch-table-body");
        if (data.is_batch) {
          batchDeck.classList.remove("hidden");
          batchBody.innerHTML = data.items
            .map(
              (it, idx) => `<tr class="batch-row-clickable" data-idx="${idx}" tabindex="0">
                <td>${esc(it.spec.title)}</td>
                <td>${esc(it.spec.resolution_label)} / ${esc(it.spec.hdr_format || "SDR")}</td>
                <td>${esc(it.spec.video_codec)} ${esc(it.spec.bit_depth)}-bit</td>
                <td>${esc(it.spec.audio_profile || it.spec.audio_codec)}</td>
                <td>${esc(it.spec.subtitle_format)}</td>
                <td>${esc(it.evaluation.verdict_label)}</td>
                <td class="mono">${it.evaluation.compat_score}</td>
              </tr>`
            )
            .join("");

          batchBody.querySelectorAll(".batch-row-clickable").forEach((tr) => {
            const pick = () => {
              const item = data.items[Number(tr.getAttribute("data-idx"))];
              if (item) renderItemDetail(item);
            };
            tr.addEventListener("click", pick);
            tr.addEventListener("keydown", (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                pick();
              }
            });
          });
        } else {
          batchDeck.classList.add("hidden");
        }

        resultsTop.classList.remove("hidden");
        resultsBottom.classList.remove("hidden");
        if (checklistCard) checklistCard.classList.add("hidden");
        if (quickNoConvertCard) quickNoConvertCard.classList.remove("hidden");
      } catch (err) {
        stateError.textContent = err.message;
        stateError.classList.remove("hidden");
      } finally {
        stateLoading.classList.add("hidden");
        analyzeBtn.disabled = false;
      }
    });
  }

  const copyBtn = document.getElementById("copy-ffmpeg-btn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const cmd = document.getElementById("ffmpeg-cmd-box")?.textContent || "";
      if (!cmd) return;
      await navigator.clipboard.writeText(cmd);
      const orig = copyBtn.innerHTML;
      copyBtn.textContent = "Tersalin";
      setTimeout(() => { copyBtn.innerHTML = orig; }, 1500);
    });
  }

  const copyDualBtn = document.getElementById("copy-dual-audio-btn");
  if (copyDualBtn) {
    copyDualBtn.addEventListener("click", async () => {
      const cmd = document.getElementById("ffmpeg-dual-audio-box")?.textContent || "";
      if (!cmd) return;
      await navigator.clipboard.writeText(cmd);
      const orig = copyDualBtn.innerHTML;
      copyDualBtn.textContent = "Tersalin";
      setTimeout(() => { copyDualBtn.innerHTML = orig; }, 1500);
    });
  }

  // 3. Benchmarks Page Logic
  const pcaCanvas = document.getElementById("pca-cluster-chart");
  const codecCanvas = document.getElementById("codec-dist-chart");
  if (pcaCanvas && codecCanvas) {
    (async () => {
      const loading = document.getElementById("benchmarks-loading");
      const errBox = document.getElementById("benchmarks-error");
      const chartsWrap = document.getElementById("benchmarks-charts");
      try {
        const resp = await fetch("/api/benchmarks-data");
        const data = await resp.json();
        if (!resp.ok) throw new Error("Gagal memuat data benchmark.");
        const groups = {};
        for (const r of data.rows) {
          const lbl = r.cluster_label || "Unassigned";
          if (!groups[lbl]) groups[lbl] = [];
          groups[lbl].push({ x: r.pca_x, y: r.pca_y });
        }
        const palette = ["#00685a", "#2563eb", "#d97706", "#64748b"];
        const datasets = Object.entries(groups).map(([lbl, pts], i) => ({
          label: lbl,
          data: pts,
          backgroundColor: palette[i % palette.length],
          pointRadius: 4,
        }));
        new Chart(pcaCanvas, {
          type: "scatter",
          data: { datasets },
          options: { responsive: true, maintainAspectRatio: false },
        });

        const dist = data.metrics?.codec_distribution || {};
        new Chart(codecCanvas, {
          type: "bar",
          data: {
            labels: Object.keys(dist),
            datasets: [{ label: "Jumlah sampel", data: Object.values(dist), backgroundColor: "#00685a", borderRadius: 6, maxBarThickness: 28 }],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { x: { beginAtZero: true } },
          },
        });

        loading.classList.add("hidden");
        chartsWrap.classList.remove("hidden");
      } catch (err) {
        loading.classList.add("hidden");
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      }
    })();

    const estBtn = document.getElementById("run-estimator-btn");
    const estBody = document.getElementById("estimator-table-body");
    if (estBtn && estBody) {
      const runEstimator = async () => {
        estBtn.disabled = true;
        try {
          const resp = await fetch("/api/predict-size", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              duration_min: document.getElementById("est-dur").value,
              resolution_label: document.getElementById("est-res").value,
              content_type: document.getElementById("est-type").value,
              audio_codec: document.getElementById("est-audio").value,
            }),
          });
          const data = await resp.json();
          estBody.innerHTML = data.predictions
            .map((p) => {
              const gb = (p.size_mb / 1024).toFixed(2);
              return `<tr>
                <td style="font-weight:600;">${esc(p.video_codec)} (${p.bit_depth}-bit)</td>
                <td class="mono">${p.bitrate_mbps} Mbps</td>
                <td class="mono">${gb} GB (${p.size_mb} MB)</td>
              </tr>`;
            })
            .join("");
        } catch (err) {
          estBody.innerHTML = `<tr><td colspan="3" style="color:var(--fail-text);">Gagal menghitung: ${esc(err.message)}</td></tr>`;
        } finally {
          estBtn.disabled = false;
        }
      };

      estBtn.addEventListener("click", runEstimator);
      ["est-dur", "est-res", "est-type", "est-audio"].forEach((id) => {
        document.getElementById(id)?.addEventListener("change", runEstimator);
      });
      runEstimator();
    }
  }

  // 4. Simulator Page Logic
  const simBtn = document.getElementById("run-sim-btn");
  let simChart = null;
  if (simBtn) {
    const runSimulator = async () => {
      const simEmpty = document.getElementById("sim-empty");
      const simErr = document.getElementById("sim-error");
      const simRes = document.getElementById("sim-results");
      simEmpty.classList.add("hidden");
      simErr.classList.add("hidden");
      simBtn.disabled = true;

      try {
        const count = Number(document.getElementById("sim-count").value || 240);
        const dur = Number(document.getElementById("sim-dur").value || 48);
        const srcCodec = document.getElementById("sim-src-codec").value;
        const dstCodec = document.getElementById("sim-dst-codec").value;

        const resp = await fetch("/api/predict-size", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            duration_min: dur,
            resolution_label: document.getElementById("sim-res").value,
            content_type: document.getElementById("sim-type").value,
            audio_codec: "AAC",
          }),
        });
        const data = await resp.json();
        const srcRow = data.predictions.find((p) => p.video_codec === srcCodec);
        const dstRow = data.predictions.find((p) => p.video_codec === dstCodec);
        const srcGB = (srcRow.size_mb * count) / 1024;
        const dstGB = (dstRow.size_mb * count) / 1024;
        const diffGB = srcGB - dstGB;
        const pct = srcGB > 0 ? (diffGB / srcGB) * 100 : 0;

        document.getElementById("sim-src-gb").textContent = `${srcGB.toFixed(1)} GB`;
        document.getElementById("sim-dst-gb").textContent = `${dstGB.toFixed(1)} GB`;
        document.getElementById("sim-save-gb").textContent = `${diffGB >= 0 ? "" : "+"}${Math.abs(diffGB).toFixed(1)} GB`;
        const srcSub = document.getElementById("sim-src-sub");
        const dstSub = document.getElementById("sim-dst-sub");
        const savePct = document.getElementById("sim-save-pct");
        if (srcSub) srcSub.textContent = `${count} video (${srcCodec})`;
        if (dstSub) dstSub.textContent = `${count} video (${dstCodec})`;
        if (savePct) savePct.textContent = diffGB >= 0 ? `${pct.toFixed(1)}% dari ruang awal` : `Lebih besar ${Math.abs(pct).toFixed(1)}%`;

        const compatTitle = document.getElementById("sim-compat-title");
        if (compatTitle) compatTitle.textContent = `Cek dukungan ${dstCodec}`;
        document.getElementById("sim-tradeoff-note").textContent =
          `Kecepatan data rata-rata berubah dari ${srcRow.bitrate_mbps} Mbps (${srcCodec}) menjadi ${dstRow.bitrate_mbps} Mbps (${dstCodec}). ` +
          (dstCodec === "AV1" || dstCodec === "HEVC"
            ? `${dstCodec} umum di TV 4K modern, tetapi TV lama dan beberapa browser mungkin perlu konversi.`
            : "Format H.264 didukung hampir semua perangkat lama maupun baru.");

        const ctx = document.getElementById("sim-bar-chart");
        if (simChart) simChart.destroy();
        simChart = new Chart(ctx, {
          type: "bar",
          data: {
            labels: [`Saat ini (${srcCodec})`, `Setelah konversi (${dstCodec})`],
            datasets: [
              {
                label: "Ukuran total (GB)",
                data: [Number(srcGB.toFixed(1)), Number(dstGB.toFixed(1))],
                backgroundColor: ["#122d33", "#00685a"],
                borderRadius: 6,
                maxBarThickness: 30,
              },
            ],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: {
                beginAtZero: true,
                title: { display: true, text: "GB" },
              },
            },
          },
        });
        simRes.classList.remove("hidden");
      } catch (err) {
        simErr.textContent = `Gagal menjalankan simulasi: ${err.message}`;
        simErr.classList.remove("hidden");
      } finally {
        simBtn.disabled = false;
      }
    };

    simBtn.addEventListener("click", runSimulator);
    runSimulator();
  }

  // 5. History & Local System Check Page Logic
  const localGrid = document.getElementById("local-check-grid");
  const histBody = document.getElementById("history-table-body");
  if (localGrid && histBody) {
    fetch("/api/local-check")
      .then((r) => r.json())
      .then((d) => {
        const box = (k, v, toneClass = "") =>
          `<div class="well"><p class="kpi-label">${k}</p><p style="margin:0; font-size:14px; font-weight:700; ${toneClass}">${esc(v)}</p></div>`;
        localGrid.innerHTML = [
          box("Sistem operasi", d.os),
          box("Python", d.python_version),
          box("ffmpeg", d.ffmpeg_installed ? "Tersedia" : "Tidak ditemukan", d.ffmpeg_installed ? "color:var(--pass-text);" : "color:var(--warn-text);"),
          box("ffprobe", d.ffprobe_installed ? "Tersedia" : "Tidak ditemukan", d.ffprobe_installed ? "color:var(--pass-text);" : "color:var(--warn-text);"),
        ].join("");
      })
      .catch(() => {
        localGrid.innerHTML = '<div class="well"><span class="status-chip status-fail">Gagal memeriksa sistem lokal</span></div>';
      });

    let currentStatusFilter = "ALL";
    const searchInput = document.getElementById("history-search");
    const pillBtns = document.querySelectorAll("#history-pill-group .pill-filter-btn");
    const loadHistory = async () => {
      const loading = document.getElementById("history-loading");
      const empty = document.getElementById("history-empty");
      const errBox = document.getElementById("history-error");
      const wrap = document.getElementById("history-table-wrap");
      loading.classList.remove("hidden");
      empty.classList.add("hidden");
      errBox.classList.add("hidden");
      wrap.classList.add("hidden");

      try {
        const q = searchInput.value.trim();
        const resp = await fetch(`/api/history?status=${encodeURIComponent(currentStatusFilter)}&q=${encodeURIComponent(q)}`);
        const data = await resp.json();
        loading.classList.add("hidden");
        if (!data.items.length) {
          empty.classList.remove("hidden");
          return;
        }
        histBody.innerHTML = data.items
          .map((row) => {
            const cls = row.verdict_code === "DIRECT_PLAY" ? "status-pass" : row.verdict_code === "LIGHT_FIX" ? "status-warn" : "status-fail";
            return `<tr>
              <td class="table-title-cell" title="${esc(row.media_title)}">${esc(row.media_title)}</td>
              <td>${esc(row.target_profile)}</td>
              <td class="mono">${esc(row.resolution_label)} / ${esc(row.video_codec)} ${row.bit_depth}-bit / ${esc(row.audio_codec)} / Sub:${esc(row.subtitle_format)}</td>
              <td><span class="status-chip ${cls}">${esc(row.verdict_label)}</span></td>
              <td class="mono">${row.compat_score}</td>
              <td class="mono">${esc(row.created_at)}</td>
              <td><button type="button" class="btn-secondary btn-sm delete-hist-btn" data-id="${row.id}">Hapus</button></td>
            </tr>`;
          })
          .join("");
        wrap.classList.remove("hidden");

        document.querySelectorAll(".delete-hist-btn").forEach((b) => {
          b.addEventListener("click", async () => {
            if (b.getAttribute("data-confirm") !== "1") {
              b.setAttribute("data-confirm", "1");
              b.textContent = "Yakin hapus?";
              b.classList.add("status-fail");
              setTimeout(() => {
                if (b.isConnected && b.getAttribute("data-confirm") === "1") {
                  b.removeAttribute("data-confirm");
                  b.textContent = "Hapus";
                  b.classList.remove("status-fail");
                }
              }, 3500);
              return;
            }
            const id = b.getAttribute("data-id");
            b.disabled = true;
            await fetch(`/api/history/${id}`, { method: "DELETE" });
            loadHistory();
          });
        });
      } catch (err) {
        loading.classList.add("hidden");
        errBox.textContent = `Gagal memuat riwayat: ${err.message}`;
        errBox.classList.remove("hidden");
      }
    };

    pillBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        pillBtns.forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        currentStatusFilter = btn.getAttribute("data-status") || "ALL";
        loadHistory();
      });
    });
    searchInput.addEventListener("input", loadHistory);
    loadHistory();
  }

  // 6. Empty-State Quick Sample Trigger on Analyzer
  const emptySampleBtn = document.getElementById("empty-try-sample-btn");
  if (emptySampleBtn) {
    emptySampleBtn.addEventListener("click", () => {
      const manualTab = document.querySelector('.tab-btn[data-mode="manual"]');
      if (manualTab) manualTab.click();
      const analyzeButton = document.getElementById("analyze-btn");
      if (analyzeButton) analyzeButton.click();
    });
  }

  // 7. A2UI Declarative Short-Q&A Chatbot Renderer & Controller
  const chatToggle = document.getElementById("a2ui-chat-toggle");
  const chatPanel = document.getElementById("a2ui-chat-panel");
  const chatClose = document.getElementById("a2ui-chat-close");
  const chatMessages = document.getElementById("a2ui-chat-messages");
  const chatForm = document.getElementById("a2ui-chat-form");
  const chatInput = document.getElementById("a2ui-chat-input");
  const chatSend = document.getElementById("a2ui-chat-send");
  const chatCounter = document.getElementById("a2ui-char-count");

  const renderA2UISurface = (messages, rawPayload, onAction) => {
    const surfaceUpdate = messages.find((m) => m.surfaceUpdate)?.surfaceUpdate;
    const beginRendering = messages.find((m) => m.beginRendering)?.beginRendering;
    if (!surfaceUpdate || !beginRendering) return null;

    const byId = new Map();
    for (const item of surfaceUpdate.components || []) {
      if (item.id && item.component) byId.set(item.id, item.component);
    }

    const buildNode = (compId) => {
      const comp = byId.get(compId);
      if (!comp) return document.createTextNode("");

      if (comp.Card) {
        const el = document.createElement("div");
        el.className = "a2ui-card";
        if (comp.Card.child) el.appendChild(buildNode(comp.Card.child));
        return el;
      }
      if (comp.Column) {
        const el = document.createElement("div");
        el.className = "a2ui-col";
        for (const cid of comp.Column.children || []) el.appendChild(buildNode(cid));
        return el;
      }
      if (comp.Row) {
        const el = document.createElement("div");
        el.className = "a2ui-row";
        for (const cid of comp.Row.children || []) el.appendChild(buildNode(cid));
        return el;
      }
      if (comp.Text) {
        const hint = comp.Text.usageHint || "body";
        const el = document.createElement(hint === "h3" ? "h3" : "p");
        el.className = hint === "h3" ? "a2ui-title" : hint === "bullet" ? "a2ui-bullet" : "a2ui-body";
        el.textContent = comp.Text.text || "";
        return el;
      }
      if (comp.Badge) {
        const tone = comp.Badge.tone || "neutral";
        const cls = tone === "pass" ? "status-pass" : tone === "warn" ? "status-warn" : "status-neutral";
        const el = document.createElement("span");
        el.className = `status-chip ${cls}`;
        el.textContent = comp.Badge.label || "Info";
        return el;
      }
      if (comp.CodeBlock) {
        const wrap = document.createElement("div");
        wrap.className = "a2ui-code-wrap";
        const pre = document.createElement("pre");
        pre.className = "a2ui-code";
        pre.textContent = comp.CodeBlock.code || "";
        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "a2ui-action-btn";
        copyBtn.textContent = "Salin perintah";
        copyBtn.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(comp.CodeBlock.code || "");
            copyBtn.textContent = "Tersalin";
            setTimeout(() => {
              copyBtn.textContent = "Salin perintah";
            }, 1500);
          } catch (_) {}
        });
        wrap.appendChild(pre);
        wrap.appendChild(copyBtn);
        return wrap;
      }
      if (comp.ActionButton) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "a2ui-action-btn";
        btn.textContent = comp.ActionButton.label || "Tanya lagi";
        btn.addEventListener("click", () => {
          const act = comp.ActionButton.action || {};
          if (act.name === "navigate" && typeof act.url === "string" && act.url.startsWith("/")) {
            window.location.href = act.url;
            return;
          }
          const prompt = act.prompt || comp.ActionButton.label;
          if (prompt && onAction) onAction(prompt);
        });
        return btn;
      }
      return document.createTextNode("");
    };

    const rootEl = buildNode(beginRendering.root || "root");
    const wireDetails = document.createElement("details");
    wireDetails.className = "a2ui-wire";
    const wireSummary = document.createElement("summary");
    const u = rawPayload?.usage || {};
    wireSummary.textContent = `Lihat Wire A2UI (${rawPayload?.model || "gemini"}, ${u.prompt_tokens || 0}+${u.output_tokens || 0} tok)`;
    const wirePre = document.createElement("pre");
    wirePre.textContent = JSON.stringify(messages, null, 2);
    wireDetails.appendChild(wireSummary);
    wireDetails.appendChild(wirePre);
    rootEl.appendChild(wireDetails);
    return rootEl;
  };

  if (chatToggle && chatPanel && chatForm && chatInput && chatMessages) {
    const activePage = document.body.dataset.activePage || "analyzer";
    const starterByPage = {
      analyzer: [
        "Cara pakai halaman Cek Video?",
        "Kenapa TV gagal putar MKV?",
        "Jelaskan hasil cek videoku",
      ],
      benchmarks: [
        "Cara baca grafik Data & ML?",
        "Apa arti skor R2 dan Silhouette?",
        "Cara pakai kalkulator ukuran?",
      ],
      simulator: [
        "Cara pakai Simulator?",
        "Lebih hemat HEVC atau AV1?",
        "Apakah aman untuk TV lama?",
      ],
      history: [
        "Cara pasang ffmpeg di Windows?",
        "Apa guna cek sistem lokal?",
        "Cara hapus riwayat tersimpan?",
      ],
    };

    const starterRow = document.getElementById("a2ui-starter-row");
    const ctxTitleEl = document.getElementById("a2ui-context-title");
    const ctxDetailEl = document.getElementById("a2ui-context-detail");
    const pageLabels = {
      analyzer: ["Cek video", "Belum ada video yang dicek"],
      benchmarks: ["Lab ML & Data", "399 sampel latih dan kalkulator ukuran"],
      simulator: ["Simulasi penyimpanan", "Hitung hemat ruang migrasi codec"],
      history: ["Riwayat & Sistem", "Pemeriksaan ffmpeg dan riwayat lokal"],
    };
    if (ctxTitleEl && ctxDetailEl && !window.__lastAnalysisContext) {
      const [pt, pd] = pageLabels[activePage] || pageLabels.analyzer;
      ctxTitleEl.textContent = pt;
      ctxDetailEl.textContent = pd;
    }
    const chatHistory = [];
    const setDrawerOpen = (open) => {
      chatPanel.classList.toggle("hidden", !open);
      chatToggle.setAttribute("aria-expanded", String(open));
      if (open) chatInput.focus();
    };

    chatToggle.addEventListener("click", () => {
      const isHidden = chatPanel.classList.contains("hidden");
      setDrawerOpen(isHidden);
    });
    if (chatClose) chatClose.addEventListener("click", () => setDrawerOpen(false));

    chatInput.addEventListener("input", () => {
      if (chatCounter) chatCounter.textContent = `${chatInput.value.length}/280`;
    });

    const getPageContext = () => {
      if (window.__lastAnalysisContext) return window.__lastAnalysisContext;
      if (activePage === "simulator") {
        const dst = document.getElementById("sim-dst-gb")?.textContent || "";
        const src = document.getElementById("sim-src-gb")?.textContent || "";
        return src && dst && src !== "0 GB" ? `Simulasi: ${src} -> ${dst}.` : "Pengguna berada di Simulator Penyimpanan.";
      }
      if (activePage === "benchmarks") {
        return "Pengguna berada di halaman Data & ML (399 sampel, GradientBoosting, K-Means K=4).";
      }
      if (activePage === "history") {
        return "Pengguna berada di halaman Riwayat & Sistem Lokal.";
      }
      return "";
    };

    const sendChatQuestion = async (qText) => {
      const q = (qText || "").trim();
      if (!q) return;

      const userBubble = document.createElement("div");
      userBubble.className = "a2ui-user-bubble";
      userBubble.textContent = q;
      chatMessages.appendChild(userBubble);

      const loadingCard = document.createElement("div");
      loadingCard.className = "a2ui-card";
      const skel = document.createElement("div");
      skel.className = "skeleton-stack";
      skel.innerHTML = '<div class="skeleton-bar" style="width:50%;"></div><div class="skeleton-bar" style="width:90%;"></div>';
      loadingCard.appendChild(skel);
      chatMessages.appendChild(loadingCard);
      chatMessages.scrollTop = chatMessages.scrollHeight;

      chatInput.value = "";
      if (chatCounter) chatCounter.textContent = "0/280";
      chatSend.disabled = true;

      try {
        const resp = await fetch("/api/chat-a2ui", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: q,
            page: activePage,
            context: getPageContext(),
            history: chatHistory.slice(-2),
          }),
        });
        const data = await resp.json();
        loadingCard.remove();

        const surfaceEl = renderA2UISurface(data.messages || [], data, sendChatQuestion);
        if (surfaceEl) {
          chatMessages.appendChild(surfaceEl);
          if (data.summary_text) chatHistory.push({ q, a: data.summary_text });
        }
      } catch (err) {
        loadingCard.remove();
        const errCard = document.createElement("div");
        errCard.className = "a2ui-card";
        errCard.textContent = `Gagal menghubungi asisten: ${err.message}`;
        chatMessages.appendChild(errCard);
      } finally {
        chatSend.disabled = false;
        chatMessages.scrollTop = chatMessages.scrollHeight;
      }
    };

    if (starterRow) {
      const prompts = starterByPage[activePage] || starterByPage.analyzer;
      prompts.forEach((p) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "a2ui-action-btn a2ui-starter-btn";
        b.textContent = p;
        b.addEventListener("click", () => sendChatQuestion(p));
        starterRow.appendChild(b);
      });
    }

    chatForm.addEventListener("submit", (e) => {
      e.preventDefault();
      sendChatQuestion(chatInput.value);
    });
  }
})();
