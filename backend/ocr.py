"""Text extraction — Reader Agent's eyes.

Honest OCR policy (see kanoon.py docstring):
* ``.txt``  -> read directly (ocr_mode "text")
* ``.pdf``  -> system ``pdftotext`` (ocr_mode "pdf-text"); if the tool is
  missing or the PDF has no extractable text, ocr_mode "unavailable"
* photo (``.png``/``.jpg``/``.jpeg``/``.webp``) -> Tesseract ONLY if the
  ``pytesseract`` package is importable AND the ``tesseract`` binary is on
  PATH (ocr_mode "tesseract"). Otherwise ocr_mode "unavailable" and empty
  text — never a faked OCR result.
"""

import os
import shutil
import subprocess

MAX_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".png", ".jpg", ".jpeg", ".webp"}


def _tesseract_available() -> bool:
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract  # noqa: F401
        return True
    except Exception:
        return False


def extract_text(path: str, filename: str) -> tuple:
    """Return (text, ocr_mode, note). Text is '' when extraction is not possible."""
    ext = os.path.splitext(filename.lower())[1]
    if ext == ".txt":
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.read(), "text", "Text file read directly — no OCR needed."
        except Exception as exc:
            return "", "unavailable", f"Could not read text file: {exc}"
    if ext == ".pdf":
        if shutil.which("pdftotext") is None:
            return "", "unavailable", "pdftotext is not installed, so this PDF cannot be read here."
        try:
            out = subprocess.run(["pdftotext", "-layout", path, "-"],
                                 capture_output=True, timeout=30)
            text = out.stdout.decode("utf-8", errors="replace").strip()
            if text:
                return text, "pdf-text", "Text extracted from PDF with pdftotext."
            return "", "unavailable", "This PDF has no extractable text (it may be a scanned image)."
        except Exception as exc:
            return "", "unavailable", f"PDF extraction failed: {exc}"
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        if not _tesseract_available():
            return ("", "unavailable",
                    "No OCR engine is installed in this environment, so photos cannot be read "
                    "automatically. Use the paste-text option instead, or install Tesseract.")
        try:
            import pytesseract
            from PIL import Image
            text = pytesseract.image_to_string(Image.open(path)).strip()
            if text:
                return text, "tesseract", "Photo read with Tesseract OCR."
            return "", "unavailable", "Tesseract found no readable text in this photo."
        except Exception as exc:
            return "", "unavailable", f"OCR failed: {exc}"
    return "", "unavailable", f"Unsupported file type: {ext or 'unknown'}"
