"""Parse user-submitted docx files into structured chunks."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from docx import Document

CHARS_PER_PAGE = 1800
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _estimate_page(char_count: int) -> int:
    return max(1, char_count // CHARS_PER_PAGE + 1)


def _extract_images(path: Path, image_dir: Path | None) -> list[dict]:
    images: list[dict] = []
    if image_dir is None:
        return images

    image_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        media_files = [
            name
            for name in archive.namelist()
            if name.startswith("word/media/") and not name.endswith("/")
        ]
        for index, media_name in enumerate(media_files, start=1):
            suffix = Path(media_name).suffix or ".png"
            image_path = image_dir / f"image-{index:03d}{suffix}"
            image_path.write_bytes(archive.read(media_name))
            images.append(
                {
                    "image_id": f"img-{index:03d}",
                    "path": str(image_path),
                    "page": 1,
                }
            )
    return images


def parse_docx(path: Path, image_dir: Path | None = None) -> dict:
    document = Document(str(path))
    chunks: list[dict] = []
    char_count = 0
    paragraph_index = 0
    table_index = 0

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        paragraph_index += 1
        char_count += len(text)
        chunks.append(
            {
                "chunk_id": f"p-{paragraph_index:03d}",
                "text": text,
                "page": _estimate_page(char_count),
                "source": "paragraph",
            }
        )

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if not cells:
                continue
            table_index += 1
            text = " | ".join(cells)
            char_count += len(text)
            chunks.append(
                {
                    "chunk_id": f"t-{table_index:03d}",
                    "text": text,
                    "page": _estimate_page(char_count),
                    "source": "table",
                }
            )

    images = _extract_images(path, image_dir)

    return {
        "source_file": str(path),
        "chunks": chunks,
        "images": images,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse docx into JSON chunks")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--image-dir")
    args = parser.parse_args()

    image_dir = Path(args.image_dir) if args.image_dir else None
    parsed = parse_docx(Path(args.input), image_dir=image_dir)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(parsed['chunks'])} chunks to {output_path}")


if __name__ == "__main__":
    main()
