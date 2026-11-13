"""
Universal File Converter — Flask Web Application
=================================================
Run locally:   python app.py
Production:    gunicorn app:app --bind 0.0.0.0:8000 --workers 2 --timeout 300
"""

import os
import uuid
import threading
import time
import json
import zipfile
from pathlib import Path
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename

# Import the converter engine (same directory)
import sys
sys.path.insert(0, os.path.dirname(__file__))
from converter import route, batch_convert, ext

app = Flask(__name__)

# Allow CORS for all API routes (needed when frontend is on different domain)
@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response

app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB

UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/uc_uploads"))
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", "/tmp/uc_outputs"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Job tracker (in-memory; swap for Redis in production) ──────────────────
jobs: dict[str, dict] = {}
jobs_lock = threading.Lock()


def cleanup_old_files(max_age_minutes: int = 60):
    """Remove files older than max_age_minutes from upload/output dirs."""
    cutoff = time.time() - max_age_minutes * 60
    for d in (UPLOAD_DIR, OUTPUT_DIR):
        for f in d.iterdir():
            if f.is_file() and f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)


def run_conversion_job(job_id: str, input_path: str, output_path: str):
    """Run a conversion in a background thread and update job status."""
    with jobs_lock:
        jobs[job_id]["status"] = "running"
    try:
        ok = route(input_path, output_path)
        with jobs_lock:
            if ok and Path(output_path).exists():
                jobs[job_id]["status"] = "done"
                jobs[job_id]["output"] = output_path
                jobs[job_id]["size"]   = Path(output_path).stat().st_size
            else:
                jobs[job_id]["status"] = "error"
                jobs[job_id]["error"]  = "Conversion failed — unsupported format pair or corrupt file."
    except Exception as e:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"]  = str(e)


def run_batch_job(job_id: str, input_dir: str, output_dir: str, to_fmt: str):
    """Run a batch conversion in background."""
    with jobs_lock:
        jobs[job_id]["status"] = "running"
    try:
        summary = batch_convert(input_dir, output_dir, to_fmt, recursive=False)
        # Zip all outputs
        zip_path = OUTPUT_DIR / f"{job_id}_batch.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in Path(output_dir).iterdir():
                if f.is_file():
                    zf.write(f, f.name)
        with jobs_lock:
            jobs[job_id]["status"]  = "done"
            jobs[job_id]["output"]  = str(zip_path)
            jobs[job_id]["size"]    = zip_path.stat().st_size
            jobs[job_id]["summary"] = summary
    except Exception as e:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"]  = str(e)


# ─────────────────────────────────────────────────────────────────────────────
# API ROUTES
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/convert", methods=["POST"])
def api_convert():
    """Upload a file + target format → returns job_id."""
    cleanup_old_files()

    if "file" not in request.files:
        return jsonify(error="No file provided"), 400

    f       = request.files["file"]
    to_fmt  = request.form.get("to", "").strip().lower().lstrip(".")

    if not f.filename:
        return jsonify(error="Empty filename"), 400
    if not to_fmt:
        return jsonify(error="Target format required"), 400

    job_id    = str(uuid.uuid4())
    safe_name = secure_filename(f.filename)
    in_path   = UPLOAD_DIR / f"{job_id}_{safe_name}"
    out_name  = Path(safe_name).stem + "." + to_fmt
    out_path  = OUTPUT_DIR / f"{job_id}_{out_name}"

    f.save(str(in_path))

    with jobs_lock:
        jobs[job_id] = {
            "status":    "queued",
            "filename":  safe_name,
            "to":        to_fmt,
            "out_name":  out_name,
            "created":   time.time(),
        }

    t = threading.Thread(target=run_conversion_job,
                         args=(job_id, str(in_path), str(out_path)),
                         daemon=True)
    t.start()

    return jsonify(job_id=job_id, status="queued")


@app.route("/api/batch", methods=["POST"])
def api_batch():
    """Upload multiple files + target format → returns job_id."""
    cleanup_old_files()

    files  = request.files.getlist("files")
    to_fmt = request.form.get("to", "").strip().lower().lstrip(".")

    if not files:
        return jsonify(error="No files provided"), 400
    if not to_fmt:
        return jsonify(error="Target format required"), 400

    job_id   = str(uuid.uuid4())
    in_dir   = UPLOAD_DIR / job_id
    out_dir  = OUTPUT_DIR / job_id
    in_dir.mkdir(parents=True)
    out_dir.mkdir(parents=True)

    saved = []
    for f in files:
        if f.filename:
            safe = secure_filename(f.filename)
            p    = in_dir / safe
            f.save(str(p))
            saved.append(safe)

    with jobs_lock:
        jobs[job_id] = {
            "status":  "queued",
            "files":   saved,
            "to":      to_fmt,
            "created": time.time(),
            "batch":   True,
        }

    t = threading.Thread(target=run_batch_job,
                         args=(job_id, str(in_dir), str(out_dir), to_fmt),
                         daemon=True)
    t.start()

    return jsonify(job_id=job_id, status="queued", file_count=len(saved))


@app.route("/api/status/<job_id>")
def api_status(job_id):
    """Poll job status."""
    with jobs_lock:
        job = jobs.get(job_id)
    if not job:
        return jsonify(error="Job not found"), 404
    resp = {k: v for k, v in job.items() if k != "output"}
    return jsonify(resp)


@app.route("/api/download/<job_id>")
def api_download(job_id):
    """Download the converted file."""
    with jobs_lock:
        job = jobs.get(job_id)
    if not job or job["status"] != "done":
        return jsonify(error="File not ready"), 404

    out_path = job["output"]
    if not Path(out_path).exists():
        return jsonify(error="File expired or not found"), 404

    out_name = job.get("out_name") or Path(out_path).name
    if job.get("batch"):
        out_name = f"converted_batch_{job_id[:8]}.zip"

    return send_file(out_path, as_attachment=True, download_name=out_name)


@app.route("/api/formats")
def api_formats():
    """Return supported format map."""
    return jsonify(FORMAT_MAP)


FORMAT_MAP = {
    "Documents": {
        "docx": ["pdf","odt","rtf","html","txt","epub","md"],
        "doc":  ["pdf","docx","odt","rtf","txt"],
        "odt":  ["pdf","docx","rtf","txt","html"],
        "rtf":  ["pdf","docx","odt","txt"],
        "txt":  ["pdf","html","docx","md"],
        "md":   ["html","pdf","docx","rst","epub"],
        "rst":  ["html","pdf","docx","md"],
        "html": ["pdf","docx","md","txt"],
        "epub": ["pdf","docx","html","md","txt"],
        "tex":  ["pdf","html","docx"],
        "pdf":  ["docx","doc","odt","rtf","txt","html","png","jpg","webp"],
    },
    "Presentations": {
        "pptx": ["pdf","odp","html"],
        "ppt":  ["pdf","pptx","odp"],
        "odp":  ["pdf","pptx"],
    },
    "Spreadsheets": {
        "xlsx": ["pdf","csv","ods","json","tsv"],
        "xls":  ["pdf","xlsx","csv","ods"],
        "ods":  ["pdf","xlsx","csv"],
        "csv":  ["xlsx","json","tsv","jsonl","pdf"],
        "tsv":  ["csv","json","xlsx"],
        "json": ["csv","tsv","jsonl","xlsx"],
        "jsonl":["csv","json","tsv"],
    },
    "Images": {
        "jpg":  ["png","webp","pdf","bmp","tiff","ico","gif"],
        "jpeg": ["png","webp","pdf","bmp","tiff","ico"],
        "png":  ["jpg","webp","pdf","bmp","tiff","ico","gif"],
        "webp": ["jpg","png","bmp","tiff","pdf"],
        "gif":  ["png","jpg","webp","mp4"],
        "bmp":  ["png","jpg","webp","pdf"],
        "tiff": ["png","jpg","webp","pdf"],
        "svg":  ["png","jpg","pdf"],
        "heic": ["jpg","png","webp"],
    },
    "Audio": {
        "mp3":  ["wav","ogg","flac","aac","m4a","opus"],
        "wav":  ["mp3","ogg","flac","aac","m4a"],
        "flac": ["mp3","wav","ogg","m4a"],
        "ogg":  ["mp3","wav","flac"],
        "m4a":  ["mp3","wav","flac","ogg"],
        "aac":  ["mp3","wav","flac","m4a"],
        "opus": ["mp3","wav","ogg"],
        "aiff": ["mp3","wav","flac"],
    },
    "Video": {
        "mp4":  ["avi","mkv","mov","webm","gif","mp3","wav"],
        "avi":  ["mp4","mkv","mov","webm"],
        "mkv":  ["mp4","avi","mov","webm","mp3"],
        "mov":  ["mp4","avi","mkv","webm"],
        "webm": ["mp4","mkv","gif"],
        "flv":  ["mp4","avi","mkv"],
        "wmv":  ["mp4","avi","mkv"],
        "gif":  ["mp4","webm"],
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# SERVE THE FRONTEND (single HTML file)
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    html_path = Path(__file__).parent / "templates" / "index.html"
    with open(html_path, encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🚀  Universal Converter running at http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
