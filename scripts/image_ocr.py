"""Optional OCR for embedded docx images."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def ocr_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def ocr_image(path: Path, lang: str = "chi_sim") -> str:
    if not ocr_available():
        return ""
    from PIL import Image
    import pytesseract

    return pytesseract.image_to_string(Image.open(path), lang=lang).strip()


def enrich_parsed_with_ocr(parsed: dict) -> dict:
    enriched = dict(parsed)
    ocr_chunks: list[dict] = []
    for index, image in enumerate(parsed.get("images", []), start=1):
        text = ocr_image(Path(image["path"]))
        if not text:
            continue
        ocr_chunks.append(
            {
                "chunk_id": f"ocr-{index:03d}",
                "text": text,
                "page": image.get("page", 1),
                "source": "ocr",
                "image_id": image["image_id"],
            }
        )
    enriched["chunks"] = list(parsed.get("chunks", [])) + ocr_chunks
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OCR on parsed docx images")
    parser.add_argument("--parsed", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    parsed = json.loads(Path(args.parsed).read_text(encoding="utf-8"))
    enriched = enrich_parsed_with_ocr(parsed)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OCR available: {ocr_available()}; total chunks: {len(enriched['chunks'])}")


if __name__ == "__main__":
    main()
