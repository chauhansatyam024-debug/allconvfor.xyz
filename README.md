# Universal File Converter 🔄

Convert **any file format to any other** — documents, images, audio, video, data files, and more.

---

## ⚙️ System Requirements (install once)

```bash
# Ubuntu / Debian
sudo apt-get install libreoffice pandoc ffmpeg imagemagick wkhtmltopdf poppler-utils

# macOS (Homebrew)
brew install libreoffice pandoc ffmpeg imagemagick wkhtmltopdf poppler

# Python packages
pip install -r requirements.txt
```

---

## 🚀 Usage

### Single File Conversion
```bash
python converter.py <input_file> <output_file>
```

### Batch Conversion (entire folder)
```bash
python converter.py --batch <input_dir/> <output_dir/> --to <format>

# Recursive (includes subfolders)
python converter.py --batch docs/ pdfs/ --to pdf --recursive
```

### Verbose Mode
```bash
python converter.py input.docx output.pdf --verbose
```

---

## 📋 Supported Conversions

### 📄 Documents
| From | To |
|------|----|
| DOCX | PDF, ODT, RTF, HTML, TXT, EPUB |
| PDF  | DOCX, HTML, TXT, PNG, JPG |
| PPTX | PDF, ODP, HTML, PNG (per slide) |
| XLSX | PDF, CSV, ODS, JSON |
| ODT  | DOCX, PDF, RTF, TXT |
| RTF  | DOCX, PDF, ODT |
| HTML | PDF, DOCX, MD, TXT |
| MD   | HTML, PDF, DOCX, RST |
| TXT  | PDF, DOCX, HTML |
| EPUB | PDF, DOCX, HTML, MD |
| RST  | MD, HTML, PDF, DOCX |
| TEX  | PDF, HTML, DOCX |

### 🖼️ Images
| From | To |
|------|----|
| JPG / JPEG | PNG, WEBP, BMP, TIFF, ICO, PDF |
| PNG  | JPG, WEBP, BMP, TIFF, ICO, GIF, PDF |
| WEBP | JPG, PNG, TIFF, BMP |
| GIF  | PNG, JPG, WEBP, MP4 |
| SVG  | PNG, JPG, PDF |
| TIFF | PNG, JPG, WEBP, PDF |
| BMP  | PNG, JPG, WEBP |
| HEIC | JPG, PNG, WEBP |

### 🎵 Audio
| From | To |
|------|----|
| MP3  | WAV, OGG, FLAC, AAC, M4A, OPUS |
| WAV  | MP3, OGG, FLAC, AAC, AIFF |
| FLAC | MP3, WAV, OGG, AAC |
| M4A  | MP3, WAV, FLAC |
| OGG  | MP3, WAV, FLAC |
| AAC  | MP3, WAV, FLAC, M4A |

### 🎬 Video
| From | To |
|------|----|
| MP4  | AVI, MKV, MOV, WEBM, GIF, MP3, WAV |
| AVI  | MP4, MKV, MOV, WEBM |
| MKV  | MP4, AVI, MOV, WEBM |
| MOV  | MP4, AVI, WEBM |
| WEBM | MP4, MKV, GIF |
| GIF  | MP4, WEBM |
| FLV  | MP4, AVI |

### 📊 Data
| From | To |
|------|----|
| CSV  | JSON, TSV, JSONL, XLSX |
| JSON | CSV, TSV, JSONL, XLSX |
| TSV  | CSV, JSON, JSONL, XLSX |
| JSONL | CSV, JSON, TSV |
| XLSX | CSV, JSON, TSV, PDF |

---

## 💡 Examples

```bash
# Office documents
python converter.py report.docx report.pdf
python converter.py slides.pptx slides.pdf
python converter.py spreadsheet.xlsx spreadsheet.csv

# Images
python converter.py photo.png photo.webp
python converter.py scan.pdf scan_page1.jpg

# Audio / Video
python converter.py podcast.m4a podcast.mp3
python converter.py video.mp4 clip.gif
python converter.py interview.mp4 audio_only.mp3

# Markdown / Text
python converter.py README.md README.html
python converter.py notes.md notes.pdf

# Data
python converter.py data.csv data.json
python converter.py users.json users.xlsx

# Batch: all DOCX in a folder → PDF
python converter.py --batch ./documents/ ./pdfs/ --to pdf

# Batch: all images → WEBP
python converter.py --batch ./photos/ ./optimized/ --to webp

# Batch recursive
python converter.py --batch ./project/ ./output/ --to pdf --recursive
```

---

## 🔧 Engines Used

| Engine | Handles |
|--------|---------|
| **LibreOffice** | Office formats (DOCX, PPTX, XLSX, ODT, ODP, ODS, RTF...) |
| **Pandoc** | Markup/text (MD, HTML, RST, TEX, EPUB, DOCX...) |
| **FFmpeg** | Audio & Video (MP4, MP3, WAV, GIF, MKV...) |
| **ImageMagick** | Images (fallback for exotic formats) |
| **Pillow** | Images (primary raster converter) |
| **wkhtmltopdf** | HTML → PDF |
| **pdf2image** | PDF → Images |
| **img2pdf** | Images → PDF |
| **openpyxl** | XLSX read/write |
| **python-docx** | DOCX manipulation |
| **python-pptx** | PPTX manipulation |

---

## 📦 Part 2 (Coming Next)

- GUI/Web interface (drag-and-drop)
- Progress bars for batch jobs
- Format detection by file content (magic bytes)
- Conversion quality settings
- ZIP output for multi-page exports
- Config file for default settings

---

## 📝 Notes

- PDF → DOCX may lose some formatting (inherent limitation of PDF format)
- Very large video files may take several minutes
- LibreOffice batch conversions run sequentially; parallel mode coming in Part 2
