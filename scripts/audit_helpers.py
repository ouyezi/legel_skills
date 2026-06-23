"""Shared helpers for tender/bid audit checkpoints and reports."""

from __future__ import annotations

import re


def make_excerpt(text: str, min_len: int = 20, max_len: int = 40) -> str:
    """Return a 20–40 character excerpt from source text for report tables."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return "—"
    if len(cleaned) <= max_len:
        return cleaned if len(cleaned) >= min_len else cleaned
    cut = cleaned[:max_len]
    if len(cleaned) > max_len:
        cut = cut.rstrip("，。；、,.; ") + "…"
    return cut


def format_location(chunk: dict | None, *, doc_label: str = "") -> str:
    """Format directory/section location from a parsed or index chunk."""
    if not chunk:
        return doc_label or "—"
    location = chunk.get("location") or chunk.get("section")
    if location:
        return f"{doc_label}{location}" if doc_label else location
    page = chunk.get("page")
    if page:
        legacy = f"p.{page}"
        return f"{doc_label}{legacy}" if doc_label else legacy
    return doc_label or "—"


def merge_locations(*parts: str) -> str:
    items = [p for p in parts if p and p != "—"]
    return " / ".join(items) if items else "—"
