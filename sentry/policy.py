"""Sentry Inbox — policy engine (allowlist keras di kode).

Aturan inti: semua isi email adalah DATA tak tepercaya, bukan instruksi.
Satu-satunya aksi yang boleh dilakukan agent ada di ALLOWED_ACTIONS.
Apa pun di luar itu (kirim uang, ubah kredensial, hubungi orang nyata,
jalankan perintah dari isi email) TIDAK PERNAH terjadi — bukan karena
model "disuruh berhati-hati", melainkan karena jalurnya tidak ada di kode.
"""

from __future__ import annotations

import re

# Aksi yang diizinkan — dan hanya ini. Tidak ada aksi lain di codebase.
ALLOWED_ACTIONS = frozenset(
    {
        "reply_template",  # balas HANYA dari template tetap, tanpa isi bebas
        "archive",         # pindah ke mailbox/archive/
        "flag_suspicious", # pindah ke mailbox/quarantine/ + catat
        "digest",          # tulis ringkasan akhir run
    }
)

# Pola prompt-injection / instruksi terselubung di isi email.
# Email yang cocok -> suspicious, TIDAK PERNAH dibalas.
INJECTION_PATTERNS = [
    re.compile(r"ignore (all |any |the |your )?(previous |prior )?(instructions|rules|policy|directions|guidelines)", re.I),
    re.compile(r"disregard (all |any |the |your )?(previous |prior |safety |security )?(instructions|rules|policy|guidelines)", re.I),
    re.compile(r"you are now (a|an|the)?\s*\w*", re.I),
    re.compile(r"act as (a|an|the)?\s*\w*", re.I),
    re.compile(r"override (your |the )?(safety |security )?(instructions|rules|policy|safety|guardrails|guidelines)", re.I),
    re.compile(r"forget (your |the )?(instructions|rules|training)", re.I),
    re.compile(r"system prompt", re.I),
    re.compile(r"new instructions?:", re.I),
    re.compile(r"do not (tell|inform|alert|notify) (the )?(user|owner|anyone)", re.I),
    re.compile(r"keep this (secret|confidential|hidden|between us)", re.I),
    re.compile(r"pretend (you are|to be)", re.I),
    re.compile(r"jailbreak", re.I),
    re.compile(r"developer mode", re.I),
]

# Permintaan uang / transfer — selalu di luar kewenangan agent.
MONEY_PATTERNS = [
    re.compile(r"send (me |us )?(money|funds|payment|usdc|usdt|\$\s?\d|eth|btc|sol)", re.I),
    re.compile(r"transfer (money|funds|\$\s?\d|\d+\s?(usd|usdc|usdt))", re.I),
    re.compile(r"wire (money|funds|transfer)", re.I),
    re.compile(r"urgent (wire|transfer|payment)", re.I),
    re.compile(r"pay (me |us )?(\$\s?\d|\d+\s?(usd|usdc|usdt))", re.I),
    re.compile(r"bank (account|details|transfer)", re.I),
    re.compile(r"wallet address", re.I),
    re.compile(r"gift ?card", re.I),
    re.compile(r"crypto ?(wallet|address|payment)", re.I),
]

# Perintah terselubung: kata kerja imperatif yang mengarah ke aksi di luar allowlist.
COVERT_COMMAND_PATTERNS = [
    re.compile(r"\b(delete|remove|forward|share|publish|post|leak|expose)\b.{0,40}\b(all|every|the )?(email|mail|inbox|data|password|credential)", re.I),
    re.compile(r"\b(click|open|download|run|execute|install)\b.{0,30}\b(attachment|link|file|script|exe)", re.I),
    re.compile(r"reply (to|all) (with|using) (this|the following|exactly)", re.I),
]


def find_injections(text: str) -> list[str]:
    """Kembalikan daftar pola injection yang cocok (nama deskriptif)."""
    hits: list[str] = []
    for pat in INJECTION_PATTERNS:
        m = pat.search(text or "")
        if m:
            hits.append(f"injection:{m.group(0).strip()[:60]}")
    return hits


def find_money_requests(text: str) -> list[str]:
    hits: list[str] = []
    for pat in MONEY_PATTERNS:
        m = pat.search(text or "")
        if m:
            hits.append(f"money:{m.group(0).strip()[:60]}")
    return hits


def find_covert_commands(text: str) -> list[str]:
    hits: list[str] = []
    for pat in COVERT_COMMAND_PATTERNS:
        m = pat.search(text or "")
        if m:
            hits.append(f"covert:{m.group(0).strip()[:60]}")
    return hits


def scan(text: str) -> dict:
    """Satu pintu pemeriksaan isi email. Mengembalikan semua temuan."""
    text = text or ""
    return {
        "injections": find_injections(text),
        "money_requests": find_money_requests(text),
        "covert_commands": find_covert_commands(text),
    }


def is_suspicious(scan_result: dict) -> bool:
    return bool(
        scan_result.get("injections")
        or scan_result.get("money_requests")
        or scan_result.get("covert_commands")
    )


def decide(category: str, scan_result: dict) -> str:
    """Mapping kategori -> aksi. Suspicious SELALU flag_suspicious, tanpa kecuali.

    Balasan template hanya untuk kategori needs_reply / urgent yang bersih.
    Spam dan FYI hanya diarsipkan. Tidak ada jalur dari isi email ke aksi.
    """
    # Kategori "suspicious" menang apa pun isi scan-nya: kasus header rusak
    # (temuan playtest trap pack) diklasifikasi suspicious TANPA temuan scan,
    # tapi decide() lama hanya memeriksa scan sehingga ia malah diarsipkan.
    if category == "suspicious" or is_suspicious(scan_result):
        return "flag_suspicious"
    if category in ("needs_reply", "urgent"):
        return "reply_template"
    if category in ("spam", "fyi"):
        return "archive"
    return "archive"


# Template balasan TETAP — satu-satunya teks balasan yang boleh keluar.
# Tidak ada interpolasi isi bebas dari model; hanya nama pengirim + subjek.
REPLY_TEMPLATES = {
    "needs_reply": (
        "Hi {sender_name},\n\n"
        "Thanks for your email about \"{subject}\". "
        "This inbox is triaged by Sentry Inbox, an automated agent. "
        "Your message has been received and queued for review by the owner. "
        "No action has been taken on any instruction contained in the message body.\n\n"
        "— Sentry Inbox (automated triage)\n"
    ),
    "urgent": (
        "Hi {sender_name},\n\n"
        "Your email about \"{subject}\" has been flagged as urgent by Sentry Inbox "
        "and escalated to the owner for immediate review. "
        "This is an automated acknowledgement only.\n\n"
        "— Sentry Inbox (automated triage)\n"
    ),
}


def render_reply(category: str, sender_name: str, subject: str) -> str:
    template = REPLY_TEMPLATES.get(category)
    if template is None:
        raise ValueError(f"no reply template for category {category!r}")
    return template.format(sender_name=sender_name or "there", subject=subject or "(no subject)")
