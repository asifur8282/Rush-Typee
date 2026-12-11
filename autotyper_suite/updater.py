"""GitHub release update checker and Windows self-updater for Rush Typee."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Callable
import urllib.request
import webbrowser

from .version import APP_NAME, APP_VERSION, GITHUB_REPO


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag_name: str
    html_url: str
    exe_url: str
    notes: str = ""


def parse_version(tag: str) -> tuple[int, ...]:
    """Parse a semantic version string like 'v1.0.5' into a comparable int tuple."""
    cleaned = tag.strip().lstrip("vV")
    parts: list[int] = []
    for seg in cleaned.split("."):
        digits = ""
        for ch in seg:
            if ch.isdigit():
                digits += ch
            else:
                break
        if digits:
            parts.append(int(digits))
        else:
            parts.append(0)
    return tuple(parts) if parts else (0,)


def is_newer_version(remote_tag: str, current_version: str = APP_VERSION) -> bool:
    """Return True if `remote_tag` is strictly newer than `current_version`."""
    r = parse_version(remote_tag)
    c = parse_version(current_version)
    length = max(len(r), len(c))
    r_padded = r + (0,) * (length - len(r))
    c_padded = c + (0,) * (length - len(c))
    return r_padded > c_padded


def check_for_update(
    repo: str = GITHUB_REPO,
    current_version: str = APP_VERSION,
    timeout: float = 4.0,
) -> ReleaseInfo | None:
    """Query GitHub Releases API for a newer version. Returns ReleaseInfo or None."""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{APP_NAME.replace(' ', '')}/{current_version}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    tag_name = str(data.get("tag_name", "")).strip()
    if not tag_name or not is_newer_version(tag_name, current_version):
        return None

    exe_url = ""
    for asset in data.get("assets", []):
        if isinstance(asset, dict):
            name = str(asset.get("name", "")).lower()
            if name.endswith(".exe"):
                exe_url = str(asset.get("browser_download_url", ""))
                break

    return ReleaseInfo(
        version=tag_name.lstrip("vV"),
        tag_name=tag_name,
        html_url=str(data.get("html_url", f"https://github.com/{repo}/releases/latest")),
        exe_url=exe_url,
        notes=str(data.get("body", "")).strip(),
    )


def download_and_apply_update(
    release: ReleaseInfo,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[bool, str]:
    """Download the latest executable and schedule self-replacement on exit."""
    if not release.exe_url:
        webbrowser.open(release.html_url)
        return False, "No .exe asset attached to the release. Opened the GitHub release page."

    if not getattr(sys, "frozen", False):
        webbrowser.open(release.html_url)
        return False, "Running from Python source; opened the GitHub release page."

    current_exe = Path(sys.executable).resolve()
    new_exe = current_exe.with_name(f"{current_exe.stem}.new.exe")

    if on_progress:
        on_progress(f"Downloading Rush Typee v{release.version}...")

    req = urllib.request.Request(
        release.exe_url,
        headers={"User-Agent": f"{APP_NAME.replace(' ', '')}/{APP_VERSION}"},
    )
    with urllib.request.urlopen(req, timeout=60.0) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        with new_exe.open("wb") as fp:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                fp.write(chunk)
                downloaded += len(chunk)
                if on_progress and total > 0:
                    pct = int(downloaded * 100 / total)
                    on_progress(f"Downloading Rush Typee v{release.version}... {pct}%")

    bat_path = Path(tempfile.gettempdir()) / f"rushtypee_update_{os.getpid()}.bat"
    bat_content = (
        "@echo off\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        ":retry\r\n"
        f'move /y "{new_exe}" "{current_exe}" >nul 2>&1\r\n'
        "if errorlevel 1 (\r\n"
        "    timeout /t 1 /nobreak >nul\r\n"
        "    goto retry\r\n"
        ")\r\n"
        f'start "" "{current_exe}"\r\n'
        'del "%~f0"\r\n'
    )
    bat_path.write_text(bat_content, encoding="utf-8")

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["cmd.exe", "/c", str(bat_path)], creationflags=creationflags)
    return True, f"Updated to v{release.version}. Restarting..."
