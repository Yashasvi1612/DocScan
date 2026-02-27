from flask import Flask, request, render_template, send_from_directory, redirect, url_for, flash
from werkzeug.utils import secure_filename
import os
from docscan import process_path

# configuration
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'outputs')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp', 'pdf', 'docx'}

app = Flask(__name__)
app.secret_key = 'change-me-to-a-secret'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
# limit incoming request size (e.g. 32 MB)
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  # adjust as needed

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        file = request.files.get('file')
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(input_path)
            # use English OCR only
            lang = 'eng'
            img_out, text = process_path(input_path,
                                         output=None,
                                         do_ocr=True,
                                         ocr_lang=lang,
                                         save_text=True,
                                         text_output=None,
                                         outdir=app.config['OUTPUT_FOLDER'])
            base = os.path.splitext(os.path.basename(input_path))[0]
            txt_name = base + '.txt' if text else None
            return render_template('result.html',
                                   img=os.path.relpath(img_out, start=os.path.dirname(__file__)) if img_out else None,
                                   text=text,
                                   txt_file=txt_name,
                                   lang=lang)
        else:
            flash('No file selected or unsupported file type')
            return redirect(request.url)
    return render_template('index.html')


# --- error handlers --------------------------------------------------------
@app.errorhandler(400)
def bad_request(e):
    # this can happen if the multipart/form-data is malformed or missing
    flash('Bad request – check that you selected a file and the form is correct.')
    return redirect(url_for('index'))


@app.errorhandler(413)
def too_large(e):
    flash('Uploaded file is too large (max 32 MB by default).')
    return redirect(url_for('index'))


@app.route('/outputs/<path:filename>')
def outputs(filename):
    # serve generated files
    return send_from_directory(app.config['OUTPUT_FOLDER'], filename)


if __name__ == '__main__':
    app.run(debug=True)
