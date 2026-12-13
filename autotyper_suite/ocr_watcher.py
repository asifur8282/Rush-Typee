"""Offline Windows OCR capture and keyword rule matcher for Auto Replier."""

from __future__ import annotations

import asyncio
from difflib import SequenceMatcher
import io
import re
import sys

from PIL import Image, ImageGrab

from .models import AutoReplierRule


def capture_region(region: tuple[int, int, int, int] | list[int]) -> Image.Image:
    """Capture a screen bounding box (x1, y1, x2, y2) across all monitors."""
    x1, y1, x2, y2 = (int(v) for v in region)
    bbox = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    return ImageGrab.grab(bbox=bbox, all_screens=True)


async def _recognize_async(img: Image.Image) -> str:
    import winrt.windows.graphics.imaging as imaging
    import winrt.windows.media.ocr as ocr
    import winrt.windows.storage.streams as streams

    # Upscale small chat regions so small UI fonts OCR cleanly.
    if img.width < 450:
        scale = 2
        img = img.resize((img.width * scale, img.height * scale), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()

    ras = streams.InMemoryRandomAccessStream()
    writer = streams.DataWriter(ras)
    writer.write_bytes(data)
    await writer.store_async()
    await ras.flush_async()
    ras.seek(0)

    decoder = await imaging.BitmapDecoder.create_async(ras)
    bitmap = await decoder.get_software_bitmap_async()
    engine = ocr.OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        return ""
    result = await engine.recognize_async(bitmap)
    lines = [line.text.strip() for line in result.lines if line.text.strip()]
    if lines:
        return "\n".join(lines)
    return (result.text or "").strip()


def recognize_image_text(img: Image.Image) -> str:
    """Run Windows 10/11 offline OCR on a Pillow Image."""
    if sys.platform != "win32":
        return ""
    return asyncio.run(_recognize_async(img))


_TS_RE = re.compile(r"\b\d{1,2}:\d{2}(?:\s?[ap]m)?\b", re.IGNORECASE)


def _norm_line(line: str) -> str:
    """Normalize a line by stripping timestamps and extra whitespace for comparison."""
    cleaned = _TS_RE.sub("", line).strip().lower()
    return re.sub(r"\s+", " ", cleaned)


def _is_similar(a: str, b: str, threshold: float = 0.82) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    return SequenceMatcher(None, a, b).ratio() >= threshold


def extract_new_lines(
    prev_text: str,
    curr_text: str,
    recent_lines: list[str] | None = None,
) -> list[str]:
    """Return newly appeared non-empty lines, tolerating minor OCR jitter and timestamps."""
    curr_lines = [ln.strip() for ln in curr_text.splitlines() if ln.strip()]
    if not curr_lines:
        return []
    prev_lines = [ln.strip() for ln in prev_text.splitlines() if ln.strip()]
    if not prev_lines and not recent_lines:
        return curr_lines

    history_norm = [_norm_line(ln) for ln in (recent_lines or prev_lines)]

    new_lines: list[str] = []
    for ln in curr_lines:
        ln_norm = _norm_line(ln)
        if not ln_norm:
            continue
        if any(_is_similar(ln_norm, h, threshold=0.78) for h in history_norm):
            continue
        new_lines.append(ln)
    return new_lines


def _rule_matches_line(rule: AutoReplierRule, line: str) -> bool:
    kw = rule.keyword.strip()
    if rule.match_mode == "any" or kw == "*":
        return bool(line.strip())
    if not kw:
        return False
    if rule.match_mode == "contains":
        return kw.lower() in line.lower()
    if rule.match_mode == "exact":
        return line.strip().lower() == kw.lower()
    if rule.match_mode == "regex":
        try:
            return re.search(kw, line, re.IGNORECASE) is not None
        except re.error:
            return False
    return False


def match_rule(
    new_lines: list[str],
    rules: list[AutoReplierRule],
    *,
    last_reply_text: str = "",
    recent_replies: list[str] | None = None,
    last_triggered: dict[str, float] | None = None,
    now: float = 0.0,
) -> tuple[AutoReplierRule, str] | None:
    """Find the first enabled rule (outside cooldown) matching any new line."""
    triggered = last_triggered or {}
    reply_norms = [
        _norm_line(r) for r in ([last_reply_text] + (recent_replies or [])) if r and r.strip()
    ]

    for line in new_lines:
        line_norm = _norm_line(line)
        # Ignore Rush Typee's own recent replies (fuzzy match handles OCR typos)
        if any(
            rn in line_norm or _is_similar(line_norm, rn, threshold=0.75)
            for rn in reply_norms
            if rn
        ):
            continue
        for rule in rules:
            if not rule.enabled:
                continue
            prev_ts = triggered.get(rule.id, -1e9)
            if rule.cooldown_sec > 0 and (now - prev_ts) < rule.cooldown_sec:
                continue
            if _rule_matches_line(rule, line):
                return rule, line
    return None
