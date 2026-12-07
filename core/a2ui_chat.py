"""Gemini Flash Lite + A2UI declarative UI compiler for short MediaSpec IQ Q&A."""

from __future__ import annotations

import json
import os
import time
import uuid
from collections import defaultdict, deque
from typing import Any

import requests

import config

A2UI_CATALOG = frozenset({"Card", "Column", "Row", "Text", "Badge", "CodeBlock", "ActionButton"})
A2UI_CATALOG_ID = "mediaspec-a2ui-v1"
MAX_QUESTION_CHARS = 280
MAX_HISTORY_TURNS = 2
RATE_LIMIT_MAX = 12
RATE_LIMIT_WINDOW_SEC = 60.0

ALLOWED_NAV_ROUTES = {
    "/": "Buka Cek Video",
    "/benchmarks": "Buka Data & ML",
    "/simulator": "Buka Simulator",
    "/history": "Buka Riwayat",
}

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)

SYSTEM_PROMPT = (
    "Kamu adalah asisten MediaSpec IQ. Aplikasi ini punya 4 halaman: "
    "(1) / (Cek Video: cek file lokal ffprobe, MediaInfo/.nfo, nama file, ffprobe JSON, atau isi sendiri; pilih perangkat; cek kecocokan & perintah ffmpeg), "
    "(2) /benchmarks (Data & ML: grafik kluster video, sebaran format, dan kalkulator ukuran lintas format), "
    "(3) /simulator (Simulator: hitung hemat ruang penyimpanan saat migrasi codec), "
    "(4) /history (Riwayat: cek ffmpeg/ffprobe lokal dan hapus riwayat). "
    "Jawab singkat, aktif, pakai bahasa Indonesia sederhana (gaya STE100: kalimat pendek, satu ide per kalimat). "
    "Kembalikan HANYA JSON valid dengan skema: "
    '{"title":"Judul maks 7 kata",'
    '"badge":{"label":"Info|Saran|Solusi","tone":"neutral|pass|warn"},'
    '"summary":"Jawaban inti 1-2 kalimat singkat",'
    '"bullets":["maksimal 3 poin singkat"],'
    '"code":"perintah ffmpeg singkat atau string kosong",'
    '"nav":{"label":"Buka halaman terkait","url":"/|/benchmarks|/simulator|/history"} atau null,'
    '"followups":["maksimal 2 pertanyaan lanjutan singkat"]}. '
    "Jangan gunakan em dash."
)


def _check_rate_limit(client_ip: str) -> bool:
    now = time.monotonic()
    bucket = _RATE_BUCKETS[client_ip or "local"]
    while bucket and (now - bucket[0]) > RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_MAX:
        return False
    bucket.append(now)
    return True


def _sanitize_structured(raw: dict[str, Any]) -> dict[str, Any]:
    title = str(raw.get("title") or "Jawaban Singkat").replace("—", "-")[:70]
    badge_raw = raw.get("badge") if isinstance(raw.get("badge"), dict) else {}
    tone = str(badge_raw.get("tone") or "neutral").lower()
    if tone not in {"neutral", "pass", "warn"}:
        tone = "neutral"
    badge_label = str(badge_raw.get("label") or "Info")[:24]
    summary = str(raw.get("summary") or "Berikut penjelasan singkatnya.").replace("—", "-")[:400]

    bullets_in = raw.get("bullets") if isinstance(raw.get("bullets"), list) else []
    bullets = [str(b).replace("—", "-")[:160] for b in bullets_in[:3] if str(b).strip()]

    code = str(raw.get("code") or "").strip()[:320]
    nav_raw = raw.get("nav") if isinstance(raw.get("nav"), dict) else None
    nav_clean = None
    if nav_raw:
        nav_url = str(nav_raw.get("url") or "").strip()
        if nav_url in ALLOWED_NAV_ROUTES:
            nav_label = str(nav_raw.get("label") or ALLOWED_NAV_ROUTES[nav_url]).replace("—", "-")[:36]
            nav_clean = {"label": nav_label, "url": nav_url}

    followups_in = raw.get("followups") if isinstance(raw.get("followups"), list) else []
    followups = [str(f).replace("—", "-")[:80] for f in followups_in[:2] if str(f).strip()]

    return {
        "title": title,
        "badge": {"label": badge_label, "tone": tone},
        "summary": summary,
        "bullets": bullets,
        "code": code,
        "nav": nav_clean,
        "followups": followups,
    }


def compile_to_a2ui_messages(surface_id: str, structured: dict[str, Any]) -> list[dict[str, Any]]:
    """Compile validated structured response into A2UI surfaceUpdate + beginRendering messages."""
    clean = _sanitize_structured(structured)
    col_children = ["hdr-row", "txt-summary"]
    components: list[dict[str, Any]] = [
        {"id": "root", "component": {"Card": {"child": "col-main"}}},
        {"id": "hdr-row", "component": {"Row": {"children": ["txt-title", "bdg-tone"]}}},
        {"id": "txt-title", "component": {"Text": {"text": clean["title"], "usageHint": "h3"}}},
        {"id": "bdg-tone", "component": {"Badge": clean["badge"]}},
        {"id": "txt-summary", "component": {"Text": {"text": clean["summary"], "usageHint": "body"}}},
    ]

    for idx, bullet in enumerate(clean["bullets"]):
        bid = f"txt-bullet-{idx}"
        col_children.append(bid)
        components.append({"id": bid, "component": {"Text": {"text": bullet, "usageHint": "bullet"}}})

    if clean["code"]:
        col_children.append("code-cmd")
        components.append({"id": "code-cmd", "component": {"CodeBlock": {"code": clean["code"], "language": "bash"}}})

    if clean["followups"] or clean["nav"]:
        btn_ids: list[str] = []
        if clean["nav"]:
            btn_ids.append("btn-nav-0")
            components.append(
                {
                    "id": "btn-nav-0",
                    "component": {
                        "ActionButton": {
                            "label": clean["nav"]["label"],
                            "action": {"name": "navigate", "url": clean["nav"]["url"]},
                        }
                    },
                }
            )
        for idx, fq in enumerate(clean["followups"]):
            fid = f"btn-follow-{idx}"
            btn_ids.append(fid)
            components.append(
                {
                    "id": fid,
                    "component": {
                        "ActionButton": {
                            "label": fq,
                            "action": {"name": "ask_followup", "prompt": fq},
                        }
                    },
                }
            )
        col_children.append("follow-row")
        components.append({"id": "follow-row", "component": {"Row": {"children": btn_ids}}})

    components.insert(1, {"id": "col-main", "component": {"Column": {"children": col_children}}})

    # Validate every component type belongs to A2UI_CATALOG
    for item in components:
        comp_dict = item.get("component", {})
        for comp_type in comp_dict:
            if comp_type not in A2UI_CATALOG:
                raise ValueError(f"Unsupported A2UI component: {comp_type}")

    return [
        {"surfaceUpdate": {"surfaceId": surface_id, "components": components}},
        {"beginRendering": {"surfaceId": surface_id, "root": "root", "catalogId": A2UI_CATALOG_ID}},
    ]


def _extract_json_payload(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    parsed = json.loads(cleaned)
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
        return parsed[0]
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from Gemini")
    return parsed


def _call_gemini(
    question: str, context_text: str, page: str, history: list[dict[str, str]]
) -> tuple[dict[str, Any], dict[str, int], str]:
    config.load_env()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", config.GEMINI_MODEL).strip() or "gemini-3.5-flash-lite"
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum diatur.")

    contents: list[dict[str, Any]] = []
    for turn in history[-MAX_HISTORY_TURNS:]:
        q_hist = str(turn.get("q") or "").strip()[:140]
        a_hist = str(turn.get("a") or "").strip()[:140]
        if q_hist:
            contents.append({"role": "user", "parts": [{"text": q_hist}]})
        if a_hist:
            contents.append({"role": "model", "parts": [{"text": a_hist}]})

    prefix_parts = []
    if page:
        prefix_parts.append(f"Halaman aktif: {page[:30]}")
    if context_text:
        prefix_parts.append(f"Konteks: {context_text[:240]}")
    user_prompt = ("\n".join(prefix_parts) + f"\nPertanyaan: {question}") if prefix_parts else question
    contents.append({"role": "user", "parts": [{"text": user_prompt}]})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 480,
            "responseMimeType": "application/json",
        },
    }

    resp = requests.post(url, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    text_out = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "{}")
    )
    usage_raw = data.get("usageMetadata") or {}
    usage = {
        "prompt_tokens": int(usage_raw.get("promptTokenCount") or 0),
        "output_tokens": int(usage_raw.get("candidatesTokenCount") or 0),
    }
    return _extract_json_payload(text_out), usage, model


def handle_chat_request(payload: dict[str, Any], client_ip: str = "local") -> tuple[dict[str, Any], int]:
    """Process a short Q&A request and return an A2UI surface response."""
    surface_id = f"chat-{uuid.uuid4().hex[:8]}"
    question = str(payload.get("question") or "").strip()

    if not question:
        msg = compile_to_a2ui_messages(
            surface_id,
            {
                "title": "Pertanyaan Masih Kosong",
                "badge": {"label": "Info", "tone": "neutral"},
                "summary": "Tulis pertanyaan singkat seputar format video, TV, subtitle, atau perintah ffmpeg.",
                "bullets": [],
                "code": "",
                "followups": ["Bedanya MKV dan MP4?", "Kenapa subtitle bikin macet?"],
            },
        )
        return {"surface_id": surface_id, "messages": msg, "model": "local-guard", "usage": {"prompt_tokens": 0, "output_tokens": 0}, "summary_text": ""}, 400

    if len(question) > MAX_QUESTION_CHARS:
        question = question[:MAX_QUESTION_CHARS]

    if not _check_rate_limit(client_ip):
        msg = compile_to_a2ui_messages(
            surface_id,
            {
                "title": "Terlalu Banyak Pertanyaan",
                "badge": {"label": "Batas Aman", "tone": "warn"},
                "summary": "Tunggu sekitar satu menit sebelum mengirim pertanyaan baru agar pemakaian API tetap hemat.",
                "bullets": [],
                "code": "",
                "followups": [],
            },
        )
        return {"surface_id": surface_id, "messages": msg, "model": "rate-limit", "usage": {"prompt_tokens": 0, "output_tokens": 0}, "summary_text": ""}, 429

    page = str(payload.get("page") or "analyzer").strip()
    context_text = str(payload.get("context") or "").strip()
    history = payload.get("history") if isinstance(payload.get("history"), list) else []

    try:
        structured, usage, model = _call_gemini(question, context_text, page, history)
        clean = _sanitize_structured(structured)
        messages = compile_to_a2ui_messages(surface_id, clean)
        return {
            "surface_id": surface_id,
            "messages": messages,
            "model": model,
            "usage": usage,
            "summary_text": clean["summary"],
        }, 200
    except Exception:
        fallback = {
            "title": "Mode Offline / Cadangan",
            "badge": {"label": "Info", "tone": "warn"},
            "summary": "Layanan tanya jawab Gemini sedang tidak terjangkau. Kamu tetap bisa memakai analisis kecocokan 3 lapis di halaman utama.",
            "bullets": [
                "Untuk TV lama yang gagal putar MKV, cukup ganti bungkus ke MP4 (-c:v copy -c:a aac).",
                "Jika subtitle ASS/PGS bikin macet di Plex/Jellyfin, ganti ke file .SRT.",
            ],
            "code": "",
            "followups": ["Kenapa TV gagal putar MKV?"],
        }
        messages = compile_to_a2ui_messages(surface_id, fallback)
        return {
            "surface_id": surface_id,
            "messages": messages,
            "model": "fallback-offline",
            "usage": {"prompt_tokens": 0, "output_tokens": 0},
            "summary_text": fallback["summary"],
        }, 200
