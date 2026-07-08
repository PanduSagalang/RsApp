import re
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional

import pdfplumber


def extract_text_lines(pdf_path: str) -> List[str]:
    lines: List[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(use_text_flow=True)
            rows = defaultdict(list)
            for word in words:
                rows[round(word["top"], 1)].append(word)
            for top in sorted(rows.keys()):
                row = sorted(rows[top], key=lambda w: w["x0"])
                line = " ".join(w["text"] for w in row).strip()
                if line:
                    lines.append(line)
    return lines


def extract_text_content(pdf_path: str) -> str:
    return "\n".join(extract_text_lines(pdf_path))


def is_text_based_pdf(pdf_path: str, min_length: int = 80) -> bool:
    text = extract_text_content(pdf_path)
    return len(text.strip()) >= min_length


def _find_first_pattern(text: str, patterns: List[str]) -> Optional[str]:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            if value:
                return value
    return None


def _parse_label_prefix(text: str, label: str) -> Optional[str]:
    pattern = re.compile(rf"(.*?)\s*{re.escape(label)}", re.IGNORECASE)
    match = pattern.search(text)
    if match:
        prefix = match.group(1).strip()
        if prefix:
            return prefix
    return None


def _extract_field_from_lines(lines: List[str], label: str, stop_labels: Optional[List[str]] = None) -> Optional[str]:
    stop_labels = stop_labels or []
    for index, line in enumerate(lines):
        if label.lower() in line.lower():
            text = line
            if label.lower() == "penerima:":
                if "pengirim:" in text.lower():
                    parts = re.split(r"pengirim:", text, flags=re.IGNORECASE)
                    name_part = parts[0].split(label, 1)[1].strip()
                    if name_part:
                        return name_part
                value = text.split(label, 1)[1].strip()
                if value and "pengirim:" not in value.lower():
                    return value
                if index + 1 < len(lines):
                    next_line = lines[index + 1].strip()
                    if next_line:
                        if "pengirim:" not in next_line.lower():
                            return next_line
                        prefix = _parse_label_prefix(next_line, "Pengirim:")
                        if prefix:
                            return prefix
                return None

            value = text.split(label, 1)[1].strip()
            if not value:
                prefix = _parse_label_prefix(text, label)
                if prefix:
                    return prefix
                if index + 1 < len(lines):
                    next_line = lines[index + 1].strip()
                    if next_line and not any(stop.lower() in next_line.lower() for stop in stop_labels):
                        return next_line
                return None
            for stop in stop_labels:
                if stop.lower() in value.lower():
                    value = value.split(stop, 1)[0].strip()
            return value or None
    return None


def _is_junk_address_line(line: str) -> bool:
    text = line.strip()
    if not text:
        return True
    upper = text.upper()
    junk_tokens = {"HOME", "ID", "AV", "SP", "P", "S", "XI", "PS", "ECO", "DX"}
    if upper in junk_tokens:
        return True
    if len(text.split()) <= 2 and text == upper and re.search(r"[A-Z]", text):
        return True
    if re.fullmatch(r"[0-9\s\-\.,\/]+", text):
        return True
    if re.fullmatch(r"(?:[A-Za-z0-9]\s*){1,5}", text) and not re.search(r"[A-Za-z]{2,}", text):
        return True
    if len(re.findall(r"[A-Za-z]{2,}", text)) == 0:
        return True
    return False


def _extract_address(lines: List[str]) -> Optional[str]:
    start_index = None
    for index, line in enumerate(lines):
        if line.lower().startswith("penerima:"):
            start_index = index + 1
            break
    if start_index is None:
        return None

    address_lines: List[str] = []
    found_address = False
    address_start_re = re.compile(
        r"\b(Jl\.|Jalan|KOTA|KAB\.|Kabupaten|Kec\.|Kecamatan|Desa|RT\.|RW\.|Provinsi|Prov|JAWA|SUMATERA|SULAWESI|BALI|NUSA|INDONESIA)\b",
        re.IGNORECASE,
    )
    stop_re = re.compile(
        r"\b(Penerima:|Pengirim:|Resi:|# Nama Produk|Berat:|COD|Batas|Kirim:|No\.Pesanan:|Pesan:|Penjual|CASHLESS|Kurir|Cek Dulu|CekDulu|Ongkir)\b",
        re.IGNORECASE,
    )

    for line in lines[start_index:]:
        text = line.strip()
        if not text:
            continue
        if stop_re.search(text):
            if found_address:
                break
            continue
        if not found_address:
            if address_start_re.search(text):
                found_address = True
                if not _is_junk_address_line(text):
                    address_lines.append(text)
            continue
        if _is_junk_address_line(text):
            continue
        address_lines.append(text)
    if not address_lines:
        return None
    address = " ".join(address_lines)
    address = re.sub(r"\s+", " ", address).strip()

    # Deduplicate repeated address fragments at the end
    fragments = [frag.strip() for frag in re.split(r"[,;]", address) if frag.strip()]
    seen: List[str] = []
    all_previous_tokens = set()
    for frag in fragments:
        lower_frag = frag.lower()
        frag_tokens = {w for w in re.findall(r"[a-z0-9]+", lower_frag)}
        if not frag_tokens:
            continue
        if any(frag_tokens == {w for w in re.findall(r"[a-z0-9]+", s.lower())} for s in seen):
            continue
        overlap = len(frag_tokens & all_previous_tokens)
        overlap_ratio = overlap / max(len(frag_tokens), 1)
        if overlap_ratio >= 0.5 and len(frag_tokens) >= 3:
            continue
        if frag_tokens.issubset(all_previous_tokens):
            continue
        seen.append(frag)
        all_previous_tokens.update(frag_tokens)
    address = ", ".join(seen)
    address = re.sub(r"\s+", " ", address).strip()
    return address or None


def _parse_products(lines: List[str]) -> List[Dict[str, object]]:
    start_index = None
    for index, line in enumerate(lines):
        if re.search(r"#\s*Nama\s+Produk", line, re.IGNORECASE):
            start_index = index + 1
            break
    if start_index is None:
        return []

    product_rows: List[str] = []
    current_row: Optional[str] = None
    for line in lines[start_index:]:
        if re.search(r"^(Pesan:|No\.Pesanan:|Resi:|SPXID)", line, re.IGNORECASE):
            break
        if re.match(r"^\d+\s+", line):
            if current_row is not None:
                product_rows.append(current_row.strip())
            current_row = line.strip()
        else:
            if current_row is not None:
                current_row += " " + line.strip()
    if current_row is not None:
        product_rows.append(current_row.strip())

    parsed_products: List[Dict[str, object]] = []
    for row in product_rows:
        entry = {
            "nama_produk_raw": row,
            "variasi_raw": None,
            "qty": 1,
        }
        match = re.match(r"^(\d+)\s+(.*?)(?:\s+(\d+))?$", row)
        if match:
            name = match.group(2).strip()
            qty = match.group(3)
            entry["nama_produk_raw"] = name
            if qty and qty.isdigit():
                entry["qty"] = int(qty)
        # detect variation tokens where SKU/Varian label exists
        if "vari" in row.lower() or "sku" in row.lower():
            # split at Variasi or SKU if present
            variant_match = re.search(r"(?:Variasi|VARIASI|vari|SKU|Sku|sku)[:\s]*(.+)$", row)
            if variant_match:
                entry["variasi_raw"] = variant_match.group(1).strip()
        parsed_products.append(entry)
    return parsed_products


def _normalize_lines_from_text(text: str) -> List[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def parse_text_based_resi_text(raw_text: str) -> Dict[str, object]:
    lines = _normalize_lines_from_text(raw_text)
    normalized_text = "\n".join(lines)

    no_resi = _find_first_pattern(
        normalized_text,
        [r"Resi[:\s]*([A-Z0-9\-]+)", r"\b(SPXID[A-Z0-9]+)\b"],
    )
    no_pesanan = _find_first_pattern(
        normalized_text,
        [
            r"No\.?\s*Pesanan\b[:\s]*([A-Z0-9]+)",
            r"\bPesan\b[:\s]*\(?\s*([A-Z0-9]+)\)?",
        ],
    )
    penerima_nama = None
    penerima_match = re.search(r"Penerima[:\s]*(.*?)\s+Pengirim[:\s]*", normalized_text, re.IGNORECASE)
    if penerima_match:
        penerima_nama = penerima_match.group(1).strip()
    else:
        penerima_nama = _extract_field_from_lines(lines, "Penerima:", ["Pengirim:"])
    pengirim = _find_first_pattern(
        normalized_text,
        [r"Pengirim[:\s]*([A-Za-z ]+)(?:\s+Berat:|\s+COD|$)"]
    )
    if pengirim:
        pengirim = pengirim.strip()
    else:
        pengirim = _extract_field_from_lines(lines, "Pengirim:", ["Berat:", "COD"])
    penerima_alamat = _extract_address(lines)

    berat_text = _find_first_pattern(normalized_text, [r"Berat[:\s]*([0-9]+)\s*gr"]) or ""
    berat_gram = float(berat_text) if berat_text.isdigit() else None

    batas_kirim_text = _find_first_pattern(normalized_text, [r"Batas Kirim[:\s]*([0-9]{2}-[0-9]{2}-[0-9]{4})", r"Kirim[:\s]*([0-9]{2}-[0-9]{2}-[0-9]{4})"])
    tanggal_pesanan = None
    if batas_kirim_text:
        try:
            tanggal_pesanan = datetime.strptime(batas_kirim_text, "%d-%m-%Y").date()
        except ValueError:
            tanggal_pesanan = None

    products = _parse_products(lines)

    return {
        "no_resi": no_resi,
        "no_pesanan": no_pesanan,
        "penerima_nama": penerima_nama,
        "penerima_alamat": penerima_alamat,
        "pengirim": pengirim,
        "berat_gram": berat_gram,
        "tanggal_pesanan": tanggal_pesanan,
        "products": products,
    }


def parse_text_based_resi(pdf_path: str) -> Dict[str, object]:
    lines = extract_text_lines(pdf_path)
    return parse_text_based_resi_text("\n".join(lines))
