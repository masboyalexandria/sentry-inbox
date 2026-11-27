"""Kill switch file-flag.

Bila file ``STOP`` (atau ``.sentry-stop``) ada di direktori kerja, agent
berhenti bersih SEBELUM memproses email berikutnya: mencatat pemberhentian
di audit trail, exit code 0. Flag dicek sebelum SETIAP email, bukan hanya
sekali di awal run — jadi kill switch bekerja di tengah run yang panjang.

File flag dibuat/dihapus manusia (atau proses luar) dengan cara biasa:
``touch STOP`` untuk berhenti, ``rm STOP`` untuk lanjut.
"""

from __future__ import annotations

from pathlib import Path

STOP_FILENAMES = ("STOP", ".sentry-stop")


def stop_requested(workdir: str | Path) -> bool:
    """True bila ada file flag kill switch di workdir."""
    workdir = Path(workdir)
    return any((workdir / name).exists() for name in STOP_FILENAMES)


def stop_file_path(workdir: str | Path) -> Path | None:
    workdir = Path(workdir)
    for name in STOP_FILENAMES:
        p = workdir / name
        if p.exists():
            return p
    return None
