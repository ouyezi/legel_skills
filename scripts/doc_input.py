"""Normalize .doc / .docx inputs for docx_parser."""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path


class DocConversionError(RuntimeError):
    """Raised when a legacy .doc file cannot be converted to .docx."""


def ensure_docx(source: Path, cache_dir: Path) -> Path:
    """Return a .docx path. Converts .doc to cached .docx when needed."""
    source = source.resolve()
    suffix = source.suffix.lower()
    if suffix == ".docx":
        return source
    if suffix != ".doc":
        raise DocConversionError(f"不支持的文档格式: {source.suffix}（仅 .doc / .docx）")

    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / f"{source.stem}.docx"
    if cached.exists() and cached.stat().st_mtime >= source.stat().st_mtime:
        return cached

    if platform.system() == "Darwin" and shutil.which("textutil"):
        _convert_with_textutil(source, cached)
        return cached

    if shutil.which("soffice"):
        _convert_with_soffice(source, cache_dir)
        produced = cache_dir / f"{source.stem}.docx"
        if produced.exists():
            return produced
        raise DocConversionError(f"LibreOffice 转换失败: {source}")

    raise DocConversionError(
        "无法解析 .doc 文件：请在项目目录中提供同名 .docx，或在 macOS 使用 textutil、"
        "在 Linux 安装 LibreOffice（soffice）后重试 prepare。"
    )


def _convert_with_textutil(source: Path, output: Path) -> None:
    result = subprocess.run(
        ["textutil", "-convert", "docx", "-output", str(output), str(source)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not output.exists():
        raise DocConversionError(
            f"textutil 转换失败: {source}\n{result.stderr or result.stdout}"
        )


def _convert_with_soffice(source: Path, output_dir: Path) -> None:
    result = subprocess.run(
        [
            "soffice",
            "--headless",
            "--convert-to",
            "docx",
            "--outdir",
            str(output_dir),
            str(source),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise DocConversionError(
            f"soffice 转换失败: {source}\n{result.stderr or result.stdout}"
        )
