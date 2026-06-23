from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from scripts.image_ocr import (
    chi_sim_available,
    enrich_parsed_with_ocr,
    ocr_available,
    ocr_image,
    ocr_status,
    prepare_image_for_ocr,
)


def _chinese_font(size: int = 32) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    pytest.skip("No Chinese font available on this system")


def test_ocr_status_structure():
    status = ocr_status()
    assert "tesseract_installed" in status
    assert "chi_sim_available" in status
    assert "ready" in status


def test_chi_sim_available():
    assert chi_sim_available(), (
        "chi_sim not installed. Run: bash scripts/setup_ocr.sh"
    )


def test_ocr_available_when_chi_sim_present():
    assert ocr_available() is True


def test_ocr_chinese_text(tmp_path):
    img = tmp_path / "chinese.png"
    image = Image.new("RGB", (600, 120), "white")
    draw = ImageDraw.Draw(image)
    font = _chinese_font()
    draw.text((20, 40), "投标有效期90天", fill="black", font=font)
    image.save(img)

    text = ocr_image(img)
    assert "90" in text or "投标" in text or "有效期" in text


def test_prepare_image_skips_tiny_images(tmp_path):
    tiny = tmp_path / "tiny.png"
    Image.new("RGB", (20, 20), "white").save(tiny)
    assert prepare_image_for_ocr(tiny) is None


def test_ocr_skips_unsupported_svg(tmp_path):
    svg = tmp_path / "icon.svg"
    svg.write_text("<svg></svg>", encoding="utf-8")
    from scripts.image_ocr import _ocr_worker

    result = _ocr_worker(
        {
            "image_id": "img-svg",
            "index": 1,
            "path": str(svg),
            "page": 1,
        }
    )
    assert result["skipped"] is True
    assert result["text"] == ""


def test_ocr_checkpoint_resume(tmp_path):
    img = tmp_path / "chinese.png"
    image = Image.new("RGB", (600, 120), "white")
    draw = ImageDraw.Draw(image)
    font = _chinese_font()
    draw.text((20, 40), "投标保证金50000元", fill="black", font=font)
    image.save(img)

    parsed = {
        "chunks": [{"chunk_id": "p-001", "text": "正文", "page": 1, "source": "paragraph"}],
        "images": [{"image_id": "img-001", "path": str(img), "page": 1}],
    }
    cp = tmp_path / "ocr-checkpoint"

    first = enrich_parsed_with_ocr(parsed, checkpoint_dir=cp, workers=1)
    assert any(c["source"] == "ocr" for c in first["chunks"])

    second = enrich_parsed_with_ocr(parsed, checkpoint_dir=cp, workers=1)
    assert second["ocr_meta"]["processed_images"] == 1
