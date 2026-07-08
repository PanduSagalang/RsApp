import re
from typing import Dict, List, Optional

from PIL import Image, ImageFilter, ImageOps
from pdf2image import convert_from_path
from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError
import pytesseract

try:
    import fitz
except ImportError:
    fitz = None  # PyMuPDF fallback may not be installed

from .pdf_parser import parse_text_based_resi_text


def _pdf_to_images_with_fitz(pdf_path: str, dpi: int = 300) -> List[Image.Image]:
    if fitz is None:
        raise RuntimeError("PyMuPDF tidak tersedia untuk fallback PDF rendering.")

    doc = fitz.open(pdf_path)
    images: List[Image.Image] = []
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    for page in doc:
        pix = page.get_pixmap(matrix=mat, alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(image)
    return images


def _pdf_to_images(pdf_path: str, dpi: int = 300) -> List[Image.Image]:
    try:
        return convert_from_path(pdf_path, dpi=dpi)
    except (PDFInfoNotInstalledError, PDFPageCountError, OSError):
        if fitz is not None:
            return _pdf_to_images_with_fitz(pdf_path, dpi=dpi)
        raise


def _preprocess_image(image: Image.Image) -> Image.Image:
    image = image.convert("L")
    image = ImageOps.autocontrast(image)
    image = image.filter(ImageFilter.MedianFilter(size=3))
    width, height = image.size
    if width < 1200:
        ratio = 1200 / width
        image = image.resize((int(width * ratio), int(height * ratio)), Image.LANCZOS)
    return image


def _extract_text_from_image(image: Image.Image) -> str:
    image = _preprocess_image(image)
    return pytesseract.image_to_string(image, lang="ind+eng", config="--oem 3 --psm 6")


def extract_text_lines_from_ocr(pdf_path: str) -> List[str]:
    lines: List[str] = []
    try:
        images = _pdf_to_images(pdf_path)
    except (PDFInfoNotInstalledError, PDFPageCountError, OSError, RuntimeError) as exc:
        msg = (
            "Gagal membuat gambar dari PDF. "
            "Pastikan Poppler terpasang atau PyMuPDF tersedia untuk fallback. "
            f"Detail: {exc}"
        )
        raise RuntimeError(msg)

    for image in images:
        text = _extract_text_from_image(image)
        for line in text.splitlines():
            clean_line = line.strip()
            if clean_line:
                lines.append(clean_line)
    return lines


def parse_ocr_pdf(pdf_path: str) -> Dict[str, object]:
    raw_lines = extract_text_lines_from_ocr(pdf_path)
    raw_text = "\n".join(raw_lines)
    parsed = parse_text_based_resi_text(raw_text)
    parsed["raw_ocr_text"] = raw_text
    parsed["metode_ekstraksi"] = "ocr"
    return parsed
