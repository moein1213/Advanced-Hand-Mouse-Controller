"""Windows runtime path helper for MediaPipe under non-ASCII directories."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def _is_writable_ascii_dir(path: Path | None) -> bool:
    if path is None or not str(path).isascii():
        return False
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="ascii")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def resolve_ascii_base_dir() -> Path | None:
    """Return the first writable pure-ASCII base directory on Windows."""
    system_drive = os.environ.get("SystemDrive", "C:").strip() or "C:"
    raw_candidates = (
        os.environ.get("LOCALAPPDATA", "").strip(),
        tempfile.gettempdir(),
        os.environ.get("PUBLIC", "").strip(),
        str(Path(f"{system_drive}\\") / "Users" / "Public"),
        os.environ.get("ALLUSERSPROFILE", "").strip(),
    )
    for raw in raw_candidates:
        if not raw:
            continue
        candidate = Path(raw)
        if _is_writable_ascii_dir(candidate):
            return candidate
    return None


def _remove_junction(link_path: Path) -> None:
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        os.rmdir(link_path)
    except OSError:
        subprocess.run(["cmd", "/c", "rmdir", str(link_path)], check=False, capture_output=True, creationflags=no_window)


def _is_matching_junction(link_path: Path, target: Path) -> bool:
    if not link_path.exists():
        return False
    try:
        return link_path.resolve() == target.resolve()
    except OSError:
        return False


def _ensure_ascii_junction(target: Path) -> Path | None:
    base = resolve_ascii_base_dir()
    if base is None:
        return None
    digest = hashlib.sha256(str(target).encode("utf-8")).hexdigest()[:12]
    parent = base / "HandMouseController" / f"mp_{digest}"
    parent.mkdir(parents=True, exist_ok=True)
    link_path = parent / "mediapipe"
    if _is_matching_junction(link_path, target):
        return link_path
    if os.path.lexists(link_path):
        _remove_junction(link_path)
    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link_path), str(target)],
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0 or not _is_matching_junction(link_path, target):
        return None
    return link_path


def _load_solution_base() -> Any | None:
    try:
        from mediapipe.python import solution_base
    except ImportError:
        return None
    return solution_base


def ensure_mediapipe_ascii_paths() -> Path | None:
    """Redirect MediaPipe resource lookups through an ASCII junction when needed on Windows.

    MediaPipe's native C++ file loader fails on Windows when ``solution_base.__file__``
    resides inside a directory with non-ASCII characters (for example Persian folder names).
    """
    if os.name != "nt":
        return None
    solution_base = _load_solution_base()
    if solution_base is None or not getattr(solution_base, "__file__", None):
        return None
    mp_package = Path(solution_base.__file__).resolve().parents[1]
    if str(mp_package).isascii():
        return None
    ascii_mp = _ensure_ascii_junction(mp_package)
    if ascii_mp is None:
        raise RuntimeError(
            "MediaPipe cannot load graph files from a non-ASCII path on Windows and "
            "creating an ASCII runtime junction failed. Move the project or .venv to an ASCII path."
        )
    solution_base.__file__ = str(ascii_mp / "python" / "solution_base.py")
    return ascii_mp
