from pathlib import Path
from io import BytesIO
from uuid import uuid4
import secrets
import time

from flask import (
    Flask, render_template, request,
    jsonify, url_for, session
)
from PIL import Image, UnidentifiedImageError

from vernam_image import encrypt_image, decrypt_image


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.secret_key = secrets.token_hex(32)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
RESULT_DIR = BASE_DIR / "static" / "results"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
RESULT_DIR.mkdir(parents=True, exist_ok=True)


def file_size(path):
    return path.stat().st_size if path.exists() else 0


def make_image_urls(include_decrypted=False):
    cache_id = uuid4().hex

    result = {
        "original_url": url_for(
            "static", filename="uploads/original.png"
        ),
        "encrypted_url": url_for(
            "static", filename="results/encrypted.png"
        ),
        "decrypted_url": (
            url_for("static", filename="results/decrypted.png")
            if include_decrypted else None
        ),
        "cache_id": cache_id
    }

    return result


@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "GET":
        return render_template("index.html")

    try:
        action = request.form.get("action", "")

        if action == "encrypt":

            image_file = request.files.get("image")

            if image_file is None or image_file.filename == "":
                raise ValueError("Please choose an image first.")

            uploaded_bytes = image_file.read()

            if not uploaded_bytes:
                raise ValueError("The selected image is empty.")

            with Image.open(BytesIO(uploaded_bytes)) as source:
                source.load()
                image_format = source.format or "Unknown"
                width, height = source.size
                original_image = source.convert("RGBA")

            original_path = UPLOAD_DIR / "original.png"
            encrypted_path = RESULT_DIR / "encrypted.png"
            decrypted_path = RESULT_DIR / "decrypted.png"
            key_path = RESULT_DIR / "image_key.bin"

            original_image.save(original_path, format="PNG")

            if decrypted_path.exists():
                decrypted_path.unlink()

            encryption_start = time.perf_counter()

            encryption_info = encrypt_image(
                original_path,
                encrypted_path,
                key_path
            )

            encryption_time_ms = (
                time.perf_counter() - encryption_start
            ) * 1000

            session["image_encrypted"] = True

            response = {
                "success": True,
                **make_image_urls(),
                "image_info": {
                    "width": width,
                    "height": height,
                    "format": image_format,
                    "original_size": len(uploaded_bytes)
                },
                "statistics": {
                    "encryption_time_ms": round(encryption_time_ms, 3),
                    "decryption_time_ms": None,
                    "bytes_processed": encryption_info["bytes_processed"],
                    "key_size": encryption_info["key_size"],
                    "original_size": len(uploaded_bytes),
                    "encrypted_size": file_size(encrypted_path)
                }
            }

            return jsonify(response)

        elif action == "decrypt":

            if not session.get("image_encrypted"):
                raise ValueError(
                    "Please upload and encrypt an image first."
                )

            encrypted_path = RESULT_DIR / "encrypted.png"
            decrypted_path = RESULT_DIR / "decrypted.png"
            key_path = RESULT_DIR / "image_key.bin"

            if not encrypted_path.exists() or not key_path.exists():
                raise ValueError("Encrypt an image first.")

            decryption_start = time.perf_counter()

            decryption_info = decrypt_image(
                encrypted_path,
                decrypted_path,
                key_path
            )

            decryption_time_ms = (
                time.perf_counter() - decryption_start
            ) * 1000

            session["image_encrypted"] = False

            response = {
                "success": True,
                **make_image_urls(include_decrypted=True),
                "statistics": {
                    "decryption_time_ms": round(decryption_time_ms, 3),
                    "bytes_processed": decryption_info["bytes_processed"],
                    "decrypted_size": file_size(decrypted_path)
                }
            }

            return jsonify(response)

        else:
            raise ValueError("Unknown operation.")

    except (
        ValueError,
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ) as exc:

        return jsonify({
            "success": False,
            "error": str(exc) or "Could not process this image."
        }), 400


@app.route("/reset-encryption", methods=["POST"])
def reset_encryption():

    session["image_encrypted"] = False

    files_to_remove = [
        UPLOAD_DIR / "original.png",
        RESULT_DIR / "encrypted.png",
        RESULT_DIR / "decrypted.png",
        RESULT_DIR / "image_key.bin"
    ]

    for path in files_to_remove:
        if path.exists():
            path.unlink()

    return jsonify({"success": True})


@app.errorhandler(413)
def file_too_large(_error):

    return jsonify({
        "success": False,
        "error": "The image is too large. Maximum size is 10 MB."
    }), 413


if __name__ == "__main__":
    app.run(debug=True)
