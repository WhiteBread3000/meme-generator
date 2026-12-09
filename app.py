"""
Meme Generator - a small Flask + Pillow web app.

Flow of one request:
  1. receive the uploaded image and the two texts (HTML form, POST /generate)
  2. process the image with Pillow (draw top and bottom text)
  3. return the new image to the browser (embedded in the result page)
"""

import base64
import io
import logging
import os
import socket
import time

from flask import Flask, render_template, request
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

app = Flask(__name__)

# Uploads bigger than 10 MB are rejected by Flask before our code runs.
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("meme-generator")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "bmp"}
MAX_IMAGE_WIDTH = 1200  # big photos are scaled down to this width

# Bold font paths. The Docker image installs DejaVu fonts (see Dockerfile).
# The other paths are only for running without Docker (Windows / macOS).
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/impact.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]


def find_font_path():
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


FONT_PATH = find_font_path()


def load_font(size):
    if FONT_PATH:
        return ImageFont.truetype(FONT_PATH, size)
    return ImageFont.load_default(size=size)  # Pillow's built-in font


def running_in_docker():
    # Docker creates the file /.dockerenv inside every container.
    # The Dockerfile also sets RUNNING_IN_DOCKER=1.
    return os.path.exists("/.dockerenv") or os.environ.get("RUNNING_IN_DOCKER") == "1"


def docker_info():
    # Inside a container the hostname is the short container ID,
    # the same ID that "docker ps" shows in the CONTAINER ID column.
    return {
        "in_docker": running_in_docker(),
        "container_id": socket.gethostname(),
    }


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------- text drawing helpers ----------

def text_width(draw, text, font, stroke):
    left, _, right, _ = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    return right - left


def wrap_text(draw, text, font, stroke, max_width):
    """Split text into lines so that every line fits into max_width (greedy, word by word)."""
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = word if not current else current + " " + word
        if text_width(draw, candidate, font, stroke) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit_text(draw, text, img_width, img_height):
    """Find the biggest font size where the text fits into the width and ~1/3 of the height."""
    max_width = int(img_width * 0.94)
    max_height = int(img_height * 0.30)
    size = max(16, img_width // 9)

    while True:
        font = load_font(size)
        stroke = max(2, size // 15)
        lines = wrap_text(draw, text, font, stroke, max_width)
        ascent, descent = font.getmetrics()
        line_height = ascent + descent + stroke * 2
        total_height = line_height * len(lines)
        too_wide = any(text_width(draw, line, font, stroke) > max_width for line in lines)
        if (not too_wide and total_height <= max_height) or size <= 12:
            return font, stroke, lines, line_height
        size -= 2


def draw_text_block(draw, text, img_width, img_height, position):
    """Draw centered white text with a black outline at the top or bottom of the image."""
    text = text.strip().upper()
    if not text:
        return
    font, stroke, lines, line_height = fit_text(draw, text, img_width, img_height)
    margin = max(5, img_height // 40)
    block_height = line_height * len(lines)

    if position == "top":
        y = margin
    else:
        y = img_height - margin - block_height

    for line in lines:
        w = text_width(draw, line, font, stroke)
        x = (img_width - w) // 2
        draw.text((x, y), line, font=font, fill="white",
                  stroke_width=stroke, stroke_fill="black")
        y += line_height


def make_meme(image_bytes, top_text, bottom_text):
    """Step 2: process the image with Pillow. Returns JPEG bytes and the final size."""
    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)  # fix phone photos that are rotated
    img = img.convert("RGB")            # also takes only the first frame of a GIF

    if img.width > MAX_IMAGE_WIDTH:
        ratio = MAX_IMAGE_WIDTH / img.width
        img = img.resize((MAX_IMAGE_WIDTH, int(img.height * ratio)), Image.LANCZOS)

    draw = ImageDraw.Draw(img)
    draw_text_block(draw, top_text, img.width, img.height, "top")
    draw_text_block(draw, bottom_text, img.width, img.height, "bottom")

    output = io.BytesIO()
    img.save(output, format="JPEG", quality=90)
    return output.getvalue(), img.size


# ---------- routes ----------

@app.route("/")
def index():
    return render_template("index.html", docker=docker_info())


@app.route("/generate", methods=["POST"])
def generate():
    start = time.perf_counter()

    # Step 1: receive the file and the texts from the HTML form
    file = request.files.get("image")
    top_text = request.form.get("top_text", "")
    bottom_text = request.form.get("bottom_text", "")

    if file is None or file.filename == "":
        return render_template("index.html", docker=docker_info(),
                               error="Izberi sliko."), 400
    if not allowed_file(file.filename):
        return render_template("index.html", docker=docker_info(),
                               error="Dovoljeni formati: PNG, JPG, GIF, WEBP, BMP."), 400

    # Step 2: process the image
    try:
        meme_bytes, (width, height) = make_meme(file.read(), top_text, bottom_text)
    except (UnidentifiedImageError, OSError):
        return render_template("index.html", docker=docker_info(),
                               error="Datoteke ni bilo mogoče odpreti kot sliko."), 400

    elapsed_ms = (time.perf_counter() - start) * 1000
    log.info("Meme generated: file=%s size=%dx%d time=%.0f ms",
             file.filename, width, height, elapsed_ms)

    # Step 3: send the image back (as base64 inside the HTML page, nothing is saved on disk)
    meme_b64 = base64.b64encode(meme_bytes).decode("ascii")
    return render_template("result.html", docker=docker_info(), meme_b64=meme_b64,
                           width=width, height=height, elapsed_ms=round(elapsed_ms))


@app.errorhandler(413)
def too_large(_error):
    return render_template("index.html", docker=docker_info(),
                           error="Slika je prevelika (največ 10 MB)."), 413


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    log.info("Starting Meme Generator on port %d (in Docker: %s, font: %s)",
             port, running_in_docker(), FONT_PATH or "Pillow default")
    # host="0.0.0.0" = listen on all network interfaces.
    # This is required in Docker: with the default 127.0.0.1 the app would only
    # be reachable from inside the container, not from your browser.
    app.run(host="0.0.0.0", port=port)
