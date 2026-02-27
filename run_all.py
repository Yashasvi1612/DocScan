import os
import argparse
from docscan import scan_image, process_path


def process_file(path, outdir, do_ocr=False, save_text=False):
    name = os.path.splitext(os.path.basename(path))[0]
    # Let process_path decide behavior for images/pdf/docx
    try:
        img_out, text = process_path(path, output=os.path.join(outdir, f"{name}_scanned.png"),
                                     do_ocr=do_ocr, save_text=save_text, outdir=outdir)
        if img_out:
            print(f"Saved image: {img_out}")
        if text:
            print(text)
            if save_text and img_out is None:
                # text already saved by process_path for pdf/docx
                print(f"Saved OCR/text for: {path}")
    except Exception as e:
        print(f"Error processing {path}: {e}")


def main():
    parser = argparse.ArgumentParser(description="Run DocScan on a file or all images in a folder")
    parser.add_argument('input', help='input file or directory')
    parser.add_argument('-o', '--outdir', default='scanned', help='output directory')
    parser.add_argument('--ocr', action='store_true', help='run OCR')
    parser.add_argument('--save-text', action='store_true', help='save OCR text alongside images')
    args = parser.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    if os.path.isdir(args.input):
        exts = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp')
        files = [os.path.join(args.input, f) for f in os.listdir(args.input) if f.lower().endswith(exts)]
        for f in files:
            try:
                process_file(f, args.outdir, do_ocr=args.ocr, save_text=args.save_text)
            except Exception as e:
                print(f"Error processing {f}: {e}")
    else:
        process_file(args.input, args.outdir, do_ocr=args.ocr, save_text=args.save_text)


if __name__ == '__main__':
    main()
