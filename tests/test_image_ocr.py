from pathlib import Path

from scripts.image_ocr import ocr_available, ocr_image


def test_ocr_available_is_bool():
    assert isinstance(ocr_available(), bool)


def test_ocr_image_returns_string(tmp_path):
    from PIL import Image

    img = tmp_path / "test.png"
    Image.new("RGB", (200, 80), "white").save(img)
    text = ocr_image(img)
    assert isinstance(text, str)
