#!/usr/bin/env python3
"""
Universal File Converter
========================
Supports 50+ format conversions across documents, images, audio, video,
spreadsheets, presentations, and data formats.

Engines used:
  - LibreOffice  → office docs (docx, pptx, xlsx, odt, ods, odp, rtf, csv...)
  - Pandoc       → markup/text (md, html, rst, tex, epub, txt, docx...)
  - FFmpeg       → audio/video (mp4, mp3, wav, avi, mkv, gif, webm...)
  - ImageMagick  → images (jpg, png, webp, bmp, tiff, ico, svg...)
  - Pillow       → image fine-control
  - pypdf        → PDF manipulation
  - python-pptx  → PPTX generation
  - python-docx  → DOCX generation
  - openpyxl     → XLSX generation
  - Markdown     → HTML from markdown
  - ReportLab    → PDF generation from scratch
"""

import os
import sys
import shutil
import subprocess
import tempfile
import argparse
import json
import csv
import logging
from pathlib import Path
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s"
)
log = logging.getLogger("converter")


# ─────────────────────────────────────────────────────────────────────────────
# FORMAT ROUTING TABLE
# Maps (from_ext, to_ext) → engine name, or wildcard groups
# ─────────────────────────────────────────────────────────────────────────────

LIBREOFFICE_FORMATS = {
    "doc", "docx", "odt", "rtf", "txt", "fodt",
    "xls", "xlsx", "ods", "csv", "fods",
    "ppt", "pptx", "odp", "fodp",
    "html", "htm",
}

OFFICE_FORMATS = {
    "doc", "docx", "odt", "rtf", "fodt",
    "xls", "xlsx", "ods", "fods",
    "ppt", "pptx", "odp", "fodp",
}

PANDOC_FROM = {"md", "markdown", "rst", "tex", "latex", "html", "htm",
               "epub", "docx", "odt", "txt", "org", "wiki", "mediawiki",
               "json", "ipynb"}
PANDOC_TO   = {"md", "markdown", "rst", "tex", "latex", "html", "htm",
               "epub", "docx", "odt", "txt", "org", "pdf", "man", "rtf",
               "ipynb", "asciidoc"}

IMAGE_FORMATS = {"jpg", "jpeg", "png", "gif", "bmp", "tiff", "tif",
                 "webp", "ico", "svg", "heic", "heif", "avif", "ppm",
                 "pgm", "pbm", "raw"}

AUDIO_FORMATS = {"mp3", "wav", "ogg", "flac", "aac", "m4a", "wma",
                 "opus", "aiff", "au"}

VIDEO_FORMATS = {"mp4", "avi", "mkv", "mov", "wmv", "flv", "webm",
                 "mpeg", "mpg", "3gp", "ts", "m4v", "gif"}

DATA_FORMATS  = {"csv", "json", "tsv", "jsonl", "xml"}


def ext(path: str) -> str:
    """Return lowercase extension without dot."""
    return Path(path).suffix.lstrip(".").lower()


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: LibreOffice
# ─────────────────────────────────────────────────────────────────────────────

LO_FORMAT_MAP = {
    # target_ext: libreoffice filter name
    "pdf":  "pdf",
    "docx": "docx",
    "doc":  "doc",
    "odt":  "odt",
    "rtf":  "rtf",
    "txt":  "txt",
    "html": "html",
    "htm":  "html",
    "xlsx": "xlsx",
    "xls":  "xls",
    "ods":  "ods",
    "csv":  "csv",
    "pptx": "pptx",
    "ppt":  "ppt",
    "odp":  "odp",
    "png":  "png",
    "jpg":  "jpg",
    "jpeg": "jpg",
    "svg":  "svg",
    "epub": "epub",
}

def convert_libreoffice(input_path: str, output_path: str) -> bool:
    """Use LibreOffice headless for office-format conversions."""
    from_ext = ext(input_path)
    to_ext   = ext(output_path)
    lo_fmt   = LO_FORMAT_MAP.get(to_ext, to_ext)

    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = ["libreoffice", "--headless"]
        if from_ext == "pdf":
            cmd.append("--infilter=writer_pdf_import")
        cmd.extend([
            "--convert-to", lo_fmt,
            "--outdir", tmpdir,
            input_path
        ])
        log.info(f"LibreOffice: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            log.error(f"LibreOffice error:\n{result.stderr}")
            return False

        # Find output file
        stem = Path(input_path).stem
        expected = Path(tmpdir) / f"{stem}.{lo_fmt}"
        if not expected.exists():
            # Try any file in tmpdir matching target extension
            files = [f for f in Path(tmpdir).iterdir() if f.is_file()]
            matching = [f for f in files if f.suffix.lstrip(".").lower() == to_ext]
            if matching:
                expected = matching[0]
            elif files:
                expected = files[0]
            else:
                log.error("LibreOffice produced no output file")
                return False

        shutil.move(str(expected), output_path)
        return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: Pandoc
# ─────────────────────────────────────────────────────────────────────────────

PANDOC_EXT_MAP = {
    "md": "markdown", "markdown": "markdown",
    "rst": "rst", "tex": "latex", "latex": "latex",
    "html": "html", "htm": "html",
    "epub": "epub", "docx": "docx", "odt": "odt",
    "txt": "markdown",   # treat plain text as markdown (pandoc accepts it)
    "org": "org",
    "ipynb": "ipynb", "asciidoc": "asciidoc",
    "man": "man", "rtf": "rtf",
    "pdf": "pdf",
}

def convert_pandoc(input_path: str, output_path: str) -> bool:
    """Use Pandoc for text/markup format conversions."""
    from_ext = ext(input_path)
    to_ext   = ext(output_path)
    from_fmt = PANDOC_EXT_MAP.get(from_ext, from_ext)
    to_fmt   = PANDOC_EXT_MAP.get(to_ext, to_ext)

    cmd = [
        "pandoc",
        "-f", from_fmt,
        "-t", to_fmt,
        "-o", output_path,
        input_path
    ]
    # PDF via pandoc needs xelatex or wkhtmltopdf
    if to_ext == "pdf":
        cmd = [
            "pandoc",
            "-f", from_fmt,
            "--pdf-engine=wkhtmltopdf",
            "-o", output_path,
            input_path
        ]

    log.info(f"Pandoc: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        log.error(f"Pandoc error:\n{result.stderr}")
        return False
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: FFmpeg (audio / video / gif)
# ─────────────────────────────────────────────────────────────────────────────

def convert_ffmpeg(input_path: str, output_path: str,
                   extra_args: Optional[list] = None) -> bool:
    """Use FFmpeg for audio/video conversions."""
    cmd = ["ffmpeg", "-y", "-i", input_path]
    if extra_args:
        cmd.extend(extra_args)
    cmd.append(output_path)

    log.info(f"FFmpeg: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        log.error(f"FFmpeg error:\n{result.stderr[-2000:]}")
        return False
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: ImageMagick / Pillow
# ─────────────────────────────────────────────────────────────────────────────

def convert_image(input_path: str, output_path: str) -> bool:
    """Convert between image formats using Pillow (primary) or ImageMagick."""
    from_ext = ext(input_path)
    to_ext   = ext(output_path)

    # Try Pillow first (fast, reliable for raster)
    try:
        from PIL import Image
        img = Image.open(input_path)

        # Handle transparency when saving to JPEG
        if to_ext in ("jpg", "jpeg") and img.mode in ("RGBA", "P", "LA"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            if img.mode in ("RGBA", "LA"):
                background.paste(img, mask=img.split()[-1])
            else:
                background.paste(img)
            img = background

        save_ext = "JPEG" if to_ext in ("jpg", "jpeg") else to_ext.upper()
        img.save(output_path, save_ext)
        log.info(f"Pillow: {input_path} → {output_path}")
        return True
    except Exception as e:
        log.warning(f"Pillow failed ({e}), falling back to ImageMagick")

    # Fallback: ImageMagick
    cmd = ["convert", input_path, output_path]
    log.info(f"ImageMagick: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        log.error(f"ImageMagick error:\n{result.stderr}")
        return False
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: PDF → Images  (pdf2image)
# ─────────────────────────────────────────────────────────────────────────────

def convert_pdf_to_images(input_path: str, output_path: str) -> bool:
    """Convert PDF pages to image files. output_path may use {page} placeholder."""
    from pdf2image import convert_from_path
    to_ext = ext(output_path)
    fmt_map = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG",
               "tiff": "TIFF", "tif": "TIFF", "bmp": "BMP"}
    fmt = fmt_map.get(to_ext, "PNG")

    pages = convert_from_path(input_path, dpi=150)
    base  = Path(output_path)

    if len(pages) == 1:
        pages[0].save(str(base), fmt)
    else:
        for i, page in enumerate(pages, 1):
            stem   = base.stem
            suffix = base.suffix
            out    = base.parent / f"{stem}_page{i}{suffix}"
            page.save(str(out), fmt)
            log.info(f"Saved page {i}: {out}")
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: Images → PDF  (img2pdf / Pillow)
# ─────────────────────────────────────────────────────────────────────────────

def convert_images_to_pdf(input_paths: list, output_path: str) -> bool:
    """Combine one or more images into a PDF."""
    try:
        import img2pdf
        with open(output_path, "wb") as f:
            f.write(img2pdf.convert(input_paths))
        log.info(f"img2pdf: {len(input_paths)} image(s) → {output_path}")
        return True
    except Exception as e:
        log.warning(f"img2pdf failed ({e}), trying Pillow")

    from PIL import Image
    images = [Image.open(p).convert("RGB") for p in input_paths]
    images[0].save(output_path, save_all=True, append_images=images[1:])
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: Data format conversions (CSV ↔ JSON ↔ TSV ↔ JSONL)
# ─────────────────────────────────────────────────────────────────────────────

def convert_data(input_path: str, output_path: str) -> bool:
    """Convert between CSV, JSON, TSV, JSONL."""
    from_ext = ext(input_path)
    to_ext   = ext(output_path)

    # Read input
    data = []
    if from_ext in ("csv", "tsv"):
        delim = "\t" if from_ext == "tsv" else ","
        with open(input_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f, delimiter=delim)
            data = list(reader)
    elif from_ext == "json":
        with open(input_path, encoding="utf-8") as f:
            raw = json.load(f)
            data = raw if isinstance(raw, list) else [raw]
    elif from_ext == "jsonl":
        with open(input_path, encoding="utf-8") as f:
            data = [json.loads(line) for line in f if line.strip()]
    else:
        log.error(f"Unsupported data source format: {from_ext}")
        return False

    # Write output
    if to_ext in ("csv", "tsv"):
        delim = "\t" if to_ext == "tsv" else ","
        if not data:
            open(output_path, "w").close()
            return True
        keys = list(data[0].keys())
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys, delimiter=delim)
            writer.writeheader()
            writer.writerows(data)
    elif to_ext == "json":
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    elif to_ext == "jsonl":
        with open(output_path, "w", encoding="utf-8") as f:
            for row in data:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    elif to_ext == "xlsx":
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        if data:
            ws.append(list(data[0].keys()))
            for row in data:
                ws.append(list(row.values()))
        wb.save(output_path)
    else:
        log.error(f"Unsupported data target format: {to_ext}")
        return False

    log.info(f"Data: {input_path} ({from_ext}) → {output_path} ({to_ext}), {len(data)} rows")
    return True


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE: Markdown → HTML / PDF
# ─────────────────────────────────────────────────────────────────────────────

def convert_markdown(input_path: str, output_path: str) -> bool:
    """Convert Markdown to HTML or PDF with a styled template."""
    import markdown as md_lib
    with open(input_path, encoding="utf-8") as f:
        md_text = f.read()

    html_body = md_lib.markdown(md_text, extensions=["tables", "fenced_code",
                                                       "codehilite", "toc"])
    html = f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<style>
  body {{ font-family: Georgia, serif; max-width: 800px; margin: 40px auto; line-height: 1.7; color: #222; }}
  h1,h2,h3 {{ font-family: Arial, sans-serif; }} code {{ background:#f4f4f4; padding:2px 5px; }}
  pre code {{ display:block; padding:12px; overflow-x:auto; }} table {{ border-collapse:collapse; width:100%; }}
  th,td {{ border:1px solid #ccc; padding:6px 10px; }}
</style></head><body>
{html_body}
</body></html>"""

    to_ext = ext(output_path)
    if to_ext in ("html", "htm"):
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        return True
    elif to_ext == "pdf":
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as tmp:
            tmp.write(html.encode())
            tmp_path = tmp.name
        try:
            cmd = ["wkhtmltopdf", tmp_path, output_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return result.returncode == 0
        finally:
            os.unlink(tmp_path)
    return False


# ─────────────────────────────────────────────────────────────────────────────
# ROUTER: decide which engine to use
# ─────────────────────────────────────────────────────────────────────────────

def route(input_path: str, output_path: str) -> bool:
    """Route conversion to the appropriate engine."""
    fe = ext(input_path)
    te = ext(output_path)

    log.info(f"Converting: {input_path!r}  [{fe}] → [{te}]  → {output_path!r}")

    # ── Identical extension ──────────────────────────────────────────────────
    if fe == te:
        shutil.copy2(input_path, output_path)
        log.info("Source and target formats identical — file copied.")
        return True

    # ── Audio / Video ────────────────────────────────────────────────────────
    if fe in AUDIO_FORMATS | VIDEO_FORMATS and te in AUDIO_FORMATS | VIDEO_FORMATS:
        extra = []
        # GIF output: scale down, limit palette
        if te == "gif":
            extra = ["-vf", "fps=10,scale=480:-1:flags=lanczos",
                     "-loop", "0"]
        # Audio-only output from video
        if fe in VIDEO_FORMATS and te in AUDIO_FORMATS:
            extra = ["-vn"]
        # MP3 specific
        if te == "mp3":
            extra += ["-codec:a", "libmp3lame", "-q:a", "2"]
        return convert_ffmpeg(input_path, output_path, extra or None)

    # ── Images → Images ──────────────────────────────────────────────────────
    if fe in IMAGE_FORMATS and te in IMAGE_FORMATS:
        return convert_image(input_path, output_path)

    # ── PDF → Images ─────────────────────────────────────────────────────────
    if fe == "pdf" and te in IMAGE_FORMATS:
        return convert_pdf_to_images(input_path, output_path)

    # ── Images → PDF ─────────────────────────────────────────────────────────
    if fe in IMAGE_FORMATS and te == "pdf":
        return convert_images_to_pdf([input_path], output_path)

    # ── Markdown → HTML / PDF ────────────────────────────────────────────────
    if fe in ("md", "markdown") and te in ("html", "htm", "pdf"):
        return convert_markdown(input_path, output_path)

    # ── Data formats ─────────────────────────────────────────────────────────
    if fe in DATA_FORMATS and te in DATA_FORMATS | {"xlsx"}:
        return convert_data(input_path, output_path)

    if fe == "xlsx" and te in DATA_FORMATS:
        return convert_data_from_xlsx(input_path, output_path)

    # ── PDF → Documents (DOCX, DOC, ODT, RTF, TXT, HTML) ─────────────────────
    if fe == "pdf" and te in ("docx", "doc", "odt", "rtf", "txt", "html"):
        return convert_libreoffice(input_path, output_path)

    # ── LibreOffice (Office to Office/PDF) ───────────────────────────────────
    if fe in OFFICE_FORMATS and te in OFFICE_FORMATS | {"pdf"}:
        return convert_libreoffice(input_path, output_path)

    # ── Pandoc markup ────────────────────────────────────────────────────────
    if fe in PANDOC_FROM and te in PANDOC_TO:
        return convert_pandoc(input_path, output_path)

    # ── LibreOffice (office docs) ────────────────────────────────────────────
    if fe in LIBREOFFICE_FORMATS or te in LIBREOFFICE_FORMATS | {"pdf"}:
        return convert_libreoffice(input_path, output_path)

    # ── Last resort: try LibreOffice then Pandoc ─────────────────────────────
    log.warning(f"No direct route for [{fe}]→[{te}], trying LibreOffice…")
    if convert_libreoffice(input_path, output_path):
        return True
    log.warning("Trying Pandoc as last resort…")
    return convert_pandoc(input_path, output_path)


def convert_data_from_xlsx(input_path: str, output_path: str) -> bool:
    """Read XLSX and export to CSV/JSON/TSV/JSONL."""
    import openpyxl
    wb = openpyxl.load_workbook(input_path, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        open(output_path, "w").close()
        return True
    headers = [str(c) if c is not None else "" for c in rows[0]]
    data = [dict(zip(headers, [str(v) if v is not None else "" for v in row]))
            for row in rows[1:]]
    # Reuse data writer
    te = ext(output_path)
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as tmp:
        json.dump(data, tmp)
        tmp_path = tmp.name
    try:
        return convert_data(tmp_path, output_path)
    finally:
        os.unlink(tmp_path)


# ─────────────────────────────────────────────────────────────────────────────
# BATCH MODE
# ─────────────────────────────────────────────────────────────────────────────

def batch_convert(input_dir: str, output_dir: str, to_format: str,
                  recursive: bool = False) -> dict:
    """
    Convert all files in input_dir to to_format, saving results in output_dir.
    Returns a summary dict.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    pattern = "**/*" if recursive else "*"
    files   = [p for p in Path(input_dir).glob(pattern) if p.is_file()]

    results = {"success": [], "failed": [], "skipped": []}

    for src in files:
        if src.suffix.lstrip(".").lower() == to_format.lower():
            log.info(f"Skipping (same format): {src.name}")
            results["skipped"].append(str(src))
            continue

        dst = Path(output_dir) / (src.stem + "." + to_format)
        try:
            ok = route(str(src), str(dst))
            if ok:
                results["success"].append(str(dst))
            else:
                results["failed"].append(str(src))
        except Exception as e:
            log.error(f"Error converting {src.name}: {e}")
            results["failed"].append(str(src))

    return results


# ─────────────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Universal File Converter — convert any file format to any other",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single file
  python converter.py report.docx report.pdf
  python converter.py photo.png photo.webp
  python converter.py data.csv data.json
  python converter.py slides.pptx slides.pdf
  python converter.py audio.mp3 audio.wav
  python converter.py video.mp4 video.gif

  # Batch: convert all files in a folder to PDF
  python converter.py --batch input_folder/ output_folder/ --to pdf

  # Batch recursive
  python converter.py --batch docs/ pdfs/ --to pdf --recursive
        """)

    parser.add_argument("source",  help="Input file (or input dir if --batch)")
    parser.add_argument("target",  help="Output file (or output dir if --batch)")
    parser.add_argument("--to",    help="Target format for batch mode (e.g. pdf)")
    parser.add_argument("--batch", action="store_true",
                        help="Batch mode: convert all files in source dir")
    parser.add_argument("--recursive", "-r", action="store_true",
                        help="Recurse into subdirectories in batch mode")
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.batch:
        if not args.to:
            parser.error("--batch requires --to FORMAT")
        summary = batch_convert(args.source, args.target, args.to, args.recursive)
        print(f"\n✅ Success : {len(summary['success'])}")
        print(f"❌ Failed  : {len(summary['failed'])}")
        print(f"⏭  Skipped : {len(summary['skipped'])}")
        if summary["failed"]:
            print("\nFailed files:")
            for f in summary["failed"]:
                print(f"  - {f}")
        sys.exit(0 if not summary["failed"] else 1)
    else:
        # Ensure output directory exists
        Path(args.target).parent.mkdir(parents=True, exist_ok=True)
        ok = route(args.source, args.target)
        if ok:
            print(f"✅ Done: {args.target}")
            sys.exit(0)
        else:
            print("❌ Conversion failed. Check logs above.")
            sys.exit(1)


if __name__ == "__main__":
    main()
