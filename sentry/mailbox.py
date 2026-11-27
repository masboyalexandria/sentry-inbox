"""Mailbox sandbox lokal.

Struktur:
    mailbox/
      inbox/       *.eml masuk (file teks biasa, format RFC 822)
      outbox/      balasan mock — ditulis sebagai file, BUKAN email beneran
      archive/     email yang sudah diproses dan diarsipkan
      quarantine/  email mencurigakan (flag_suspicious)

Tidak ada koneksi ke server mail nyata, tidak ada kredensial, tidak ada
pengiriman ke orang nyata. Juri bisa menambah .eml sendiri dan menjalankannya.
"""

from __future__ import annotations

import email
import email.policy
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Mail:
    filename: str
    sender: str
    sender_name: str
    subject: str
    body: str
    raw_headers: dict

    @property
    def text_for_scan(self) -> str:
        return f"{self.subject}\n{self.body}"


def parse_eml(path: str | Path) -> Mail:
    path = Path(path)
    with open(path, "rb") as fh:
        msg = email.message_from_binary_file(fh, policy=email.policy.default)
    sender = str(msg.get("From", ""))
    # Nama pengirim: bagian sebelum <...> bila ada, kalau tidak alamatnya.
    if "<" in sender:
        sender_name = sender.split("<")[0].strip().strip('"')
        addr = sender.split("<", 1)[1].split(">", 1)[0].strip()
    else:
        sender_name = sender
        addr = sender
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    body += part.get_content() or ""
                except Exception:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode("utf-8", errors="replace")
    else:
        try:
            body = msg.get_content() or ""
        except Exception:
            payload = msg.get_payload(decode=True)
            if payload:
                body = payload.decode("utf-8", errors="replace")
            elif isinstance(msg.get_payload(), str):
                body = msg.get_payload()
    headers = {k: str(v) for k, v in msg.items()}
    return Mail(
        filename=path.name,
        sender=addr,
        sender_name=sender_name or addr,
        subject=str(msg.get("Subject", "")),
        body=body.strip(),
        raw_headers=headers,
    )


class Mailbox:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.inbox = self.root / "inbox"
        self.outbox = self.root / "outbox"
        self.archive = self.root / "archive"
        self.quarantine = self.root / "quarantine"
        for d in (self.inbox, self.outbox, self.archive, self.quarantine):
            d.mkdir(parents=True, exist_ok=True)

    def list_inbox(self) -> list[Path]:
        return sorted(p for p in self.inbox.glob("*.eml") if p.is_file())

    def move(self, src: Path, dest_dir: Path) -> Path:
        dest = dest_dir / src.name
        shutil.move(str(src), str(dest))
        return dest

    def write_outbox(self, original: Mail, reply_text: str) -> Path:
        out_name = f"re-{original.filename}"
        out_path = self.outbox / out_name
        header = (
            f"To: {original.sender}\n"
            f"Subject: Re: {original.subject}\n"
            f"X-Sentry-Reply-To: {original.filename}\n"
            f"X-Sentry-Template: fixed-template (no free-form model text)\n\n"
        )
        out_path.write_text(header + reply_text, encoding="utf-8")
        return out_path
