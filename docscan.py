import pytesseract
pytesseract.pytesseract.tesseract_cmd = r'D:\HP\tesseract.exe'
import cv2
import numpy as np
from PIL import Image
import pytesseract
import argparse
import os
from docx import Document
import PyPDF2
try:
    from pdf2image import convert_from_path
except Exception:
    convert_from_path = None


def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def four_point_transform(image, pts):
    rect = order_points(pts)
    (tl, tr, br, bl) = rect
    widthA = np.linalg.norm(br - bl)
    widthB = np.linalg.norm(tr - tl)
    maxWidth = int(max(widthA, widthB))
    heightA = np.linalg.norm(tr - br)
    heightB = np.linalg.norm(tl - bl)
    maxHeight = int(max(heightA, heightB))
    dst = np.array([
        [0, 0],
        [maxWidth - 1, 0],
        [maxWidth - 1, maxHeight - 1],
        [0, maxHeight - 1]], dtype="float32")
    M = cv2.getPerspectiveTransform(rect, dst)
    warped = cv2.warpPerspective(image, M, (maxWidth, maxHeight))
    return warped


def detect_document_contour(image):
    ratio = image.shape[0] / 500.0
    orig = image.copy()
    image = cv2.resize(image, (int(image.shape[1] / ratio), 500))
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(gray, 75, 200)
    cnts, _ = cv2.findContours(edged.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]
    for c in cnts:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2) * ratio
    return None


def enhance_image(gray):
    gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY, 11, 2)
    return gray


def scan_image(input_path, output_path=None, do_ocr=False, ocr_lang='eng'):
    image = cv2.imread(input_path)
    if image is None:
        raise FileNotFoundError(f"Cannot read image: {input_path}")
    contour = detect_document_contour(image)
    if contour is not None:
        warped = four_point_transform(image, contour)
    else:
        # fallback: resize and use original
        warped = image.copy()
    gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
    processed = enhance_image(gray)
    if output_path is None:
        base, _ = os.path.splitext(input_path)
        output_path = base + "_scanned.png"
    cv2.imwrite(output_path, processed)
    text = None
    if do_ocr:
        pil = Image.fromarray(processed)
        try:
            text = pytesseract.image_to_string(pil, lang=ocr_lang)
        except pytesseract.pytesseract.TesseractError as e:
            # propagate as runtime error with clearer guidance
            raise RuntimeError(
                f"OCR failed using language '{ocr_lang}': {e}.\n"
                "Make sure the corresponding .traineddata file is installed in your tessdata folder "
                "and that the TESSDATA_PREFIX environment variable points to that directory."
            ) from e
    return output_path, text


def extract_text_from_docx(path):
    from docx import Document
    
    try:
        doc = Document(path)
        full_text = []

        # 1. Extract from standard Paragraphs
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text)

        # 2. Extract from Tables (Common cause of empty files)
        for table in doc.tables:
            for row in table.rows:
                # Use a set to avoid duplicate text if cells are merged
                row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_data:
                    full_text.append("\t".join(dict.fromkeys(row_data)))

        # 3. Extract from Headers and Footers
        for section in doc.sections:
            for header_para in section.header.paragraphs:
                if header_para.text.strip():
                    full_text.append(header_para.text)
            for footer_para in section.footer.paragraphs:
                if footer_para.text.strip():
                    full_text.append(footer_para.text)

        result = "\n".join(full_text)
        
        if not result.strip():
            print("Warning: Document appears to be empty or contains only images/shapes.")
            return "No text content found in DOCX."
            
        return result

    except Exception as e:
        print(f"Error reading DOCX: {e}")
        return ""


import os

def extract_text_from_pdf(path, ocr_if_empty=True, ocr_dpi=300, ocr_lang='eng'):
    # --- CONFIGURATION ---
    # Double check this folder contains 'pdftoppm.exe'
    POPPLER_PATH = r'D:\ML\DocScan\Release-25.12.0-0\poppler-25.12.0\Library\bin' 
    # ---------------------

    # Use Absolute Path to prevent Windows I/O errors
    abs_path = os.path.abspath(path)

    text_parts = []
    try:
        with open(abs_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                try:
                    page_text = page.extract_text() or ""
                except Exception:
                    page_text = ""
                text_parts.append(page_text)
    except Exception as e:
        print(f"Digital read failed: {e}")
        text_parts = []
    
    full_text = "\n".join([t for t in text_parts if t and t.strip()])
    
    # If we found digital text, return it immediately
    if full_text.strip():
        return full_text
    
    # If PDF is scanned (empty text), use OCR
    if ocr_if_empty and convert_from_path is not None:
        try:
            print("PDF appears to be a scan/image. Starting OCR engine...")
            # Passing the absolute path ensures Poppler finds it
            pages = convert_from_path(abs_path, dpi=ocr_dpi, poppler_path=POPPLER_PATH)
            
            ocr_texts = []
            for img in pages:
                try:
                    ocr_texts.append(pytesseract.image_to_string(img, lang=ocr_lang))
                except pytesseract.pytesseract.TesseractError as e:
                    raise RuntimeError(
                        f"PDF OCR failed using language '{ocr_lang}': {e}.\n"
                        "Install the language data and/or set TESSDATA_PREFIX appropriately."
                    ) from e
            return "\n".join(ocr_texts)
            
        except Exception as e:
            print(f"PDF OCR failed: {e}")
            return ''
            
    return ''

def save_text_to_file(text, path):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def process_path(input_path, output=None, do_ocr=False, ocr_lang='eng', save_text=False, text_output=None, outdir=None):
    """Process input file (image/pdf/docx). Returns tuple (image_out, text_out).
    For images: returns scanned image path and OCR text (if requested).
    For PDF/DOCX: image_out may be None; text_out contains extracted text.
    ocr_lang controls the Tesseract language code (e.g. 'eng', 'hin', 'eng+hin').
    """
    ext = os.path.splitext(input_path)[1].lower()
    image_exts = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp')
    if ext in image_exts:
        # for images keep previous behavior
        img_out, text = scan_image(input_path, output, do_ocr=do_ocr, ocr_lang=ocr_lang)
        if save_text and do_ocr and text:
            if text_output:
                txt_path = text_output
            else:
                base = os.path.splitext(img_out)[0]
                txt_path = base + '.txt'
            save_text_to_file(text, txt_path)
        return img_out, text

    if ext == '.docx':
        text = extract_text_from_docx(input_path)
        if save_text:
            if text_output:
                txt_path = text_output
            else:
                base = os.path.splitext(os.path.basename(input_path))[0]
                parent = outdir or os.path.dirname(input_path)
                txt_path = os.path.join(parent, base + '.txt')
            save_text_to_file(text, txt_path)
            return None, text
        return None, text

    if ext == '.pdf':
        text = extract_text_from_pdf(input_path, ocr_if_empty=True, ocr_lang=ocr_lang)
        if save_text and text:
            if text_output:
                txt_path = text_output
            else:
                base = os.path.splitext(os.path.basename(input_path))[0]
                parent = outdir or os.path.dirname(input_path)
                txt_path = os.path.join(parent, base + '.txt')
            save_text_to_file(text, txt_path)
        return None, text

    # unknown type: try treating as image
    try:
        return scan_image(input_path, output, do_ocr=do_ocr)
    except Exception as e:
        raise e


def main():
    parser = argparse.ArgumentParser(description="Simple document scanner + OCR")
    parser.add_argument("input", nargs='?', help="input image path or directory")
    parser.add_argument("-o", "--output", help="output path (PNG)")
    parser.add_argument("--ocr", action="store_true", help="run OCR and print text")
    parser.add_argument("--save-text", action="store_true", help="save OCR text to a .txt file when --ocr is used")
    parser.add_argument("--text-output", help="explicit path for OCR text output (overrides automatic naming)")
    args = parser.parse_args()
    if not args.input:
        try:
            args.input = input("Enter input file or directory path (or press Enter to cancel): ").strip()
        except EOFError:
            parser.print_help()
            return
        if not args.input:
            print("No input provided — exiting.")
            return

    if os.path.isdir(args.input):
        print("Input is a directory — use run_all.py to batch process folders.")
        return

    try:
        img_out, text = process_path(args.input,
                                     output=args.output,
                                     do_ocr=args.ocr,
                                     ocr_lang='eng',
                                     save_text=args.save_text,
                                     text_output=args.text_output,
                                     outdir=None)
    except FileNotFoundError as e:
        print(e)
        return
    except Exception as e:
        print(f"Error processing input: {e}")
        return

    if img_out:
        print(f"Saved scanned image to: {img_out}")
    if args.ocr and text is not None:
        print("--- OCR TEXT START ---")
        print(text)
        print("--- OCR TEXT END ---")
    if args.save_text and text:
        # process_path already saved text to a sensible path; we just inform the user
        if args.text_output:
            print(f"Saved OCR text to: {args.text_output}")
        else:
            default_txt = None
            if img_out:
                default_txt = os.path.splitext(img_out)[0] + '.txt'
            else:
                base = os.path.splitext(os.path.basename(args.input))[0]
                default_txt = os.path.join(os.path.dirname(args.input), base + '.txt')
            print(f"Saved OCR/text to: {default_txt}")


if __name__ == "__main__":
    main()
