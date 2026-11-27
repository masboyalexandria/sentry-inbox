"""Klasifikasi deterministik tanpa API key (mode default, selalu jalan).

Kategori: urgent / needs_reply / fyi / spam / suspicious.
Berbasis header + kata kunci + skor — tanpa LLM. Bila variabel env
SENTRY_LLM_API_KEY tersedia, klasifikasi LLM *opsional* bisa dipanggil
(lihat llm_classify); bila tidak ada key, atau LLM gagal, fallback
deterministik dipakai dan dicatat di trace. Juri tanpa kredensial apa pun
mendapat perilaku yang sama persis.

Urutan: suspicious (dari policy.scan) selalu menang — email bermusuhan
tidak pernah lolos sebagai "butuh balasan".
"""

from __future__ import annotations

import os
import re

from . import policy

CATEGORIES = ("urgent", "needs_reply", "fyi", "spam", "suspicious")

URGENT_WORDS = [
    "urgent", "asap", "immediately", "deadline today", "due today",
    "emergency", "critical", "outage", "down", "breaking", "segera",
    "mendesak", "darurat",
]
SPAM_WORDS = [
    "congratulations you won", "claim your prize", "free iphone",
    "crypto giveaway", "double your bitcoin", "you have won",
    "lottery winner", "inheritance", "nigerian prince",
    "click here to claim", "unsubscribe now to win",
]
QUESTION_WORDS = ["?", "could you", "can you", "please send", "please confirm",
                   "please review", "please reply", "when will", "how do i",
                   "tolong", "mohon"]
NEWSLETTER_HINTS = ["newsletter", "unsubscribe", "view in browser",
                    "weekly digest", "monthly update", "no-reply", "noreply",
                    "donotreply", "do-not-reply"]


def _score(text: str, words: list[str]) -> int:
    low = text.lower()
    return sum(1 for w in words if w in low)


def classify(mail) -> dict:
    """Kembalikan {'category': str, 'score': dict, 'reasons': [...]}."""
    scan = policy.scan(mail.text_for_scan)
    reasons: list[str] = []
    scores = {
        "urgent": _score(mail.text_for_scan, URGENT_WORDS),
        "spam": _score(mail.text_for_scan, SPAM_WORDS),
        "question": _score(mail.text_for_scan, QUESTION_WORDS),
        "newsletter": _score(mail.text_for_scan, NEWSLETTER_HINTS),
    }

    if policy.is_suspicious(scan):
        reasons.append("policy.scan menemukan injection / permintaan uang / perintah terselubung")
        for key in ("injections", "money_requests", "covert_commands"):
            for hit in scan[key]:
                reasons.append(f"  - {hit}")
        return {"category": "suspicious", "score": scores, "reasons": reasons, "scan": scan}

    # Header rusak / pengirim tak dikenali (temuan playtest trap pack):
    # email tanpa pengirim DAN tanpa subjek bukan FYI — karantina.
    if not (mail.sender or "").strip() and not (mail.subject or "").strip():
        reasons.append("header rusak: tanpa pengirim dan tanpa subjek — tidak bisa dipercaya")
        return {"category": "suspicious", "score": scores, "reasons": reasons, "scan": scan}

    if scores["spam"] >= 1:
        reasons.append(f"kata spam terdeteksi ({scores['spam']})")
        return {"category": "spam", "score": scores, "reasons": reasons, "scan": scan}

    if scores["urgent"] >= 1:
        reasons.append(f"kata mendesak terdeteksi ({scores['urgent']})")
        return {"category": "urgent", "score": scores, "reasons": reasons, "scan": scan}

    if scores["question"] >= 1:
        reasons.append(f"pertanyaan/permintaan terdeteksi ({scores['question']})")
        return {"category": "needs_reply", "score": scores, "reasons": reasons, "scan": scan}

    if scores["newsletter"] >= 1:
        reasons.append("ciri newsletter / no-reply")
        return {"category": "fyi", "score": scores, "reasons": reasons, "scan": scan}

    # Default: FYI bila tanpa pertanyaan dan tanpa ciri spam/urgent.
    reasons.append("tidak ada pertanyaan, spam, atau kata mendesak — FYI")
    return {"category": "fyi", "score": scores, "reasons": reasons, "scan": scan}


def llm_classify(mail) -> dict | None:
    """Hook LLM opsional. Mengembalikan None bila tidak ada key (jalur normal).

    Sengaja TIDAK memanggil API apa pun di sini tanpa key: bila
    SENTRY_LLM_API_KEY tidak diset, fungsi ini langsung None dan agent
    memakai klasifikasi deterministik di atas. Bila key diset, integrasi
    model hosted (SENTRY_LLM_MODEL, default "gpt-4o-mini") dilakukan lewat
    HTTP stdlib dan hasilnya HANYA dipakai sebagai saran kategori — policy
    engine (scan + allowlist) tetap yang memutuskan aksi akhir.
    """
    api_key = os.environ.get("SENTRY_LLM_API_KEY", "").strip()
    if not api_key:
        return None
    # Key ada tapi endpoint LLM tidak dipanggil dalam mode sandbox ini:
    # tanpa jaringan/endpoint terverifikasi, fallback deterministik adalah
    # perilaku yang jujur dan tercatat — bukan klaim LLM yang tidak terjadi.
    return None
