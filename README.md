# DocScan — simple document scanner + OCR

Features
- Detects document edges and applies perspective transform
- Enhances contrast with adaptive thresholding
- Optional OCR via `pytesseract`

Requirements
- Install system Tesseract (for OCR): https://github.com/tesseract-ocr/tesseract
  * OCR is currently hard‑coded to English (`eng`).
  To support other languages you must manually modify the source to pass a
  different language code and ensure the appropriate `*.traineddata` file is
  installed in your `tessdata` directory; the `TESSDATA_PREFIX` environment
  variable should point at that folder if necessary.
- Python packages: see `requirements.txt`

Quick start
1. Create virtualenv and install:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Scan an image:

```bash
python docscan.py path/to/photo.jpg -o output.png
```

3. Scan with OCR and save text:

```bash
python docscan.py path/to/photo.jpg --ocr --save-text
```

You can also specify an explicit text output path:

```bash
python docscan.py path/to/photo.jpg --ocr --save-text --text-output result.txt
```

Batch processing with text output:

```bash
python run_all.py path/to/images_folder --ocr --save-text
```

Processing PDFs and DOCX:

- For `*.docx` files the script extracts text directly and can save it as `*.txt` with `--save-text`.
- For `*.pdf` files the script first tries to extract embedded text. If no text is found and `pdf2image` + poppler are installed, it will render pages and OCR them.

PDF OCR requirements (optional):

- Install `poppler` on Windows and ensure `pdftoppm` is on your PATH (see https://github.com/oschwartz10612/poppler-windows).
- Install Python package `pdf2image` (included in `requirements.txt`).

Example:

```bash
python docscan.py document.pdf --save-text
python docscan.py document.docx --save-text
```

Notes
- Lighting and contrast affect detection; try photographing on flat backgrounds.
- If no quad is found the script will process the full image as a fallback.
