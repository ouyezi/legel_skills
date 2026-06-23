"""OCR for embedded docx images using Tesseract + chi_sim."""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

DEFAULT_LANG = "chi_sim"
FALLBACK_LANG = "chi_sim+eng"
DEFAULT_MAX_DIMENSION = 2000
DEFAULT_MIN_SIZE = 80
DEFAULT_WORKERS = 4
OCR_SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}


def tesseract_cmd() -> str | None:
    return shutil.which("tesseract")


def ocr_available() -> bool:
    if tesseract_cmd() is None:
        return False
    try:
        import pytesseract

        if tesseract_cmd():
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd()
        pytesseract.get_tesseract_version()
        return chi_sim_available()
    except Exception:
        return False


def _list_tesseract_langs() -> list[str]:
    import pytesseract

    if tesseract_cmd():
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd()
    return pytesseract.get_languages(config="")


def chi_sim_available() -> bool:
    try:
        return DEFAULT_LANG in _list_tesseract_langs()
    except Exception:
        return False


def ocr_status() -> dict:
    cmd = tesseract_cmd()
    status = {
        "tesseract_installed": cmd is not None,
        "tesseract_path": cmd,
        "chi_sim_available": False,
        "pytesseract_available": False,
        "ready": False,
    }
    try:
        import pytesseract

        status["pytesseract_available"] = True
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
            status["tesseract_version"] = str(pytesseract.get_tesseract_version())
        status["chi_sim_available"] = chi_sim_available()
        status["ready"] = status["tesseract_installed"] and status["chi_sim_available"]
    except Exception as exc:
        status["error"] = str(exc)
    return status


def prepare_image_for_ocr(
    path: Path,
    max_dimension: int = DEFAULT_MAX_DIMENSION,
    min_size: int = DEFAULT_MIN_SIZE,
):
    from PIL import Image

    image = Image.open(path)
    width, height = image.size
    if width < min_size and height < min_size:
        return None

    if max(width, height) > max_dimension:
        scale = max_dimension / max(width, height)
        image = image.resize(
            (int(width * scale), int(height * scale)),
            Image.Resampling.LANCZOS,
        )

    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    return image.convert("L")


def ocr_image(
    path: Path,
    lang: str = FALLBACK_LANG,
    *,
    max_dimension: int = DEFAULT_MAX_DIMENSION,
    min_size: int = DEFAULT_MIN_SIZE,
    preprocess: bool = True,
) -> str:
    if not ocr_available():
        return ""

    from PIL import Image
    import pytesseract

    if tesseract_cmd():
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd()

    if preprocess:
        image = prepare_image_for_ocr(path, max_dimension=max_dimension, min_size=min_size)
        if image is None:
            return ""
    else:
        image = Image.open(path)

    return pytesseract.image_to_string(
        image,
        lang=lang,
        config="--psm 6",
    ).strip()


def _ocr_worker(payload: dict) -> dict:
    path = Path(payload["path"])
    if path.suffix.lower() not in OCR_SUPPORTED_SUFFIXES:
        return {
            "image_id": payload["image_id"],
            "index": payload["index"],
            "page": payload.get("page", 1),
            "text": "",
            "skipped": True,
            "skip_reason": f"unsupported format: {path.suffix}",
        }
    try:
        text = ocr_image(
            path,
            lang=payload.get("lang", FALLBACK_LANG),
            max_dimension=payload.get("max_dimension", DEFAULT_MAX_DIMENSION),
            min_size=payload.get("min_size", DEFAULT_MIN_SIZE),
        )
    except Exception as exc:
        return {
            "image_id": payload["image_id"],
            "index": payload["index"],
            "page": payload.get("page", 1),
            "text": "",
            "skipped": True,
            "skip_reason": str(exc),
        }
    return {
        "image_id": payload["image_id"],
        "index": payload["index"],
        "page": payload.get("page", 1),
        "text": text,
        "skipped": False,
    }


def _checkpoint_path(checkpoint_dir: Path | None) -> Path | None:
    if checkpoint_dir is None:
        return None
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    return checkpoint_dir / "ocr_progress.json"


def _load_checkpoint(path: Path | None) -> dict:
    if path is None or not path.exists():
        return {"completed": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_checkpoint(path: Path | None, data: dict) -> None:
    if path is None:
        return
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def enrich_parsed_with_ocr(
    parsed: dict,
    *,
    checkpoint_dir: Path | None = None,
    workers: int = 1,
    offset: int = 0,
    limit: int | None = None,
    max_dimension: int = DEFAULT_MAX_DIMENSION,
    min_size: int = DEFAULT_MIN_SIZE,
    lang: str = FALLBACK_LANG,
) -> dict:
    enriched = dict(parsed)
    images = parsed.get("images", [])
    checkpoint_file = _checkpoint_path(checkpoint_dir)
    progress = _load_checkpoint(checkpoint_file)
    completed: dict = progress.get("completed", {})

    slice_end = len(images) if limit is None else min(len(images), offset + limit)
    batch = images[offset:slice_end]

    pending: list[dict] = []
    for index, image in enumerate(batch, start=offset + 1):
        image_id = image["image_id"]
        if image_id in completed:
            continue
        pending.append(
            {
                "image_id": image_id,
                "index": index,
                "path": image["path"],
                "page": image.get("page", 1),
                "lang": lang,
                "max_dimension": max_dimension,
                "min_size": min_size,
            }
        )

    if workers > 1 and pending:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(_ocr_worker, item): item for item in pending}
            for future in as_completed(futures):
                result = future.result()
                completed[result["image_id"]] = result
                progress["completed"] = completed
                _save_checkpoint(checkpoint_file, progress)
    else:
        for item in pending:
            result = _ocr_worker(item)
            completed[result["image_id"]] = result
            progress["completed"] = completed
            _save_checkpoint(checkpoint_file, progress)

    ocr_chunks: list[dict] = []
    for index, image in enumerate(images, start=1):
        image_id = image["image_id"]
        cached = completed.get(image_id)
        if not cached or not cached.get("text"):
            continue
        ocr_chunks.append(
            {
                "chunk_id": f"ocr-{index:03d}",
                "text": cached["text"],
                "page": cached.get("page", image.get("page", 1)),
                "source": "ocr",
                "image_id": image_id,
            }
        )

    enriched["chunks"] = list(parsed.get("chunks", [])) + ocr_chunks
    enriched["ocr_meta"] = {
        "total_images": len(images),
        "processed_images": len(completed),
        "ocr_chunks": len(ocr_chunks),
        "offset": offset,
        "limit": limit,
    }
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OCR on parsed docx images")
    parser.add_argument("--parsed", help="Parsed docx JSON from docx_parser.py")
    parser.add_argument("--output", help="Enriched JSON output path")
    parser.add_argument("--check", action="store_true", help="Print OCR readiness status")
    parser.add_argument(
        "--checkpoint-dir",
        help="Directory for incremental OCR progress (resume on re-run)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"Parallel OCR workers (default: {DEFAULT_WORKERS})",
    )
    parser.add_argument("--offset", type=int, default=0, help="Start index for batch OCR")
    parser.add_argument("--limit", type=int, help="Max images to process in this run")
    parser.add_argument(
        "--max-dimension",
        type=int,
        default=DEFAULT_MAX_DIMENSION,
        help="Resize longer image edge before OCR",
    )
    parser.add_argument(
        "--min-size",
        type=int,
        default=DEFAULT_MIN_SIZE,
        help="Skip images smaller than this width and height",
    )
    args = parser.parse_args()

    if args.check:
        print(json.dumps(ocr_status(), ensure_ascii=False, indent=2))
        raise SystemExit(0 if ocr_available() else 1)

    if not args.parsed or not args.output:
        raise SystemExit("Provide --parsed and --output, or use --check")

    if not ocr_available():
        status = ocr_status()
        raise SystemExit(
            "OCR not ready. Run: bash scripts/setup_ocr.sh\n"
            + json.dumps(status, ensure_ascii=False, indent=2)
        )

    parsed = json.loads(Path(args.parsed).read_text(encoding="utf-8"))
    checkpoint_dir = Path(args.checkpoint_dir) if args.checkpoint_dir else None
    enriched = enrich_parsed_with_ocr(
        parsed,
        checkpoint_dir=checkpoint_dir,
        workers=max(1, args.workers),
        offset=args.offset,
        limit=args.limit,
        max_dimension=args.max_dimension,
        min_size=args.min_size,
    )
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")

    meta = enriched.get("ocr_meta", {})
    total = meta.get("total_images", 0)
    processed = meta.get("processed_images", 0)
    print(
        f"OCR batch done; images {processed}/{total}, "
        f"ocr chunks: {meta.get('ocr_chunks', 0)}, workers: {max(1, args.workers)}"
    )
    if processed < total:
        print(
            "More images remain. Re-run the same command to continue, "
            "or use --offset/--limit for manual batches."
        )


if __name__ == "__main__":
    main()
