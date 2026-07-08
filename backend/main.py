import threading
import webview
import uuid
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from pydantic import BaseModel
import uvicorn
import pytesseract
from io import BytesIO
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from .database import SessionLocal, engine
from . import models
from .pdf_parser import is_text_based_pdf, parse_text_based_resi
from .ocr_parser import parse_ocr_pdf
from sqlalchemy.orm import joinedload
from sqlalchemy import or_

class PesananProductUpdate(BaseModel):
    id: int
    nama_produk_raw: Optional[str] = None
    variasi_raw: Optional[str] = None
    qty: Optional[int] = None


class PesananUpdatePayload(BaseModel):
    no_resi: Optional[str] = None
    no_pesanan: Optional[str] = None
    penerima_nama: Optional[str] = None
    penerima_alamat: Optional[str] = None
    pengirim: Optional[str] = None
    berat_gram: Optional[float] = None
    tanggal_pesanan: Optional[str] = None
    perlu_review: Optional[bool] = None
    products: Optional[List[PesananProductUpdate]] = None


class ProdukCreate(BaseModel):
    toko_id: int
    nama_produk: str
    variasi: Optional[str] = None
    harga_beli: Optional[float] = 0.0
    harga_jual: Optional[float] = 0.0
    biaya_admin_persen: Optional[float] = 0.0
    ppn_persen: Optional[float] = 0.0


class ProdukUpdate(BaseModel):
    nama_produk: Optional[str] = None
    variasi: Optional[str] = None
    harga_beli: Optional[float] = None
    harga_jual: Optional[float] = None
    biaya_admin_persen: Optional[float] = None
    ppn_persen: Optional[float] = None


class StoreCreate(BaseModel):
    nama_toko: str


class StoreUpdate(BaseModel):
    nama_toko: Optional[str] = None


class SettingsPayload(BaseModel):
    retensi_pdf_hari: Optional[int] = None


class ReturCreate(BaseModel):
    alasan: Optional[str] = None
    jumlah_potongan: Optional[float] = 0.0


app = FastAPI()


def _get_setting(db, key: str, default: Optional[str] = None) -> Optional[str]:
    setting = db.query(models.Pengaturan).filter(models.Pengaturan.key == key).first()
    return setting.value if setting else default


def _set_setting(db, key: str, value: str) -> None:
    setting = db.query(models.Pengaturan).filter(models.Pengaturan.key == key).first()
    if setting:
        setting.value = value
    else:
        setting = models.Pengaturan(key=key, value=value)
        db.add(setting)
    db.commit()


def _save_uploaded_file(toko_id: int, upload_file: UploadFile, upload_root: Path) -> Path:
    toko_folder = upload_root / str(toko_id)
    toko_folder.mkdir(parents=True, exist_ok=True)
    filename = Path(upload_file.filename).name
    dest_path = toko_folder / filename
    if dest_path.exists():
        dest_path = toko_folder / f"{dest_path.stem}_{uuid.uuid4().hex[:8]}{dest_path.suffix}"
    with dest_path.open("wb") as f:
        f.write(upload_file.file.read())
    return dest_path


def _parse_pdf_file(file_path: Path):
    text_based = is_text_based_pdf(str(file_path))
    if text_based:
        parsed = parse_text_based_resi(str(file_path))
        parsing_mode = "text"
        perlu_review = False
    else:
        parsed = parse_ocr_pdf(str(file_path))
        parsing_mode = "ocr"
        perlu_review = True
    return parsed, parsing_mode, perlu_review


def _create_pesanan_record(db, toko_id: int, parsed: dict, file_path: Path, parsing_mode: str, perlu_review: bool):
    if not parsed.get("no_resi") and not parsed.get("no_pesanan"):
        raise ValueError("Parsing gagal menemukan nomor resi atau nomor pesanan")

    pesanan = models.Pesanan(
        toko_id=toko_id,
        no_resi=parsed.get("no_resi"),
        no_pesanan=parsed.get("no_pesanan"),
        penerima_nama=parsed.get("penerima_nama"),
        penerima_alamat=parsed.get("penerima_alamat"),
        pengirim=parsed.get("pengirim"),
        berat_gram=parsed.get("berat_gram"),
        tanggal_pesanan=parsed.get("tanggal_pesanan"),
        status="aktif",
        sumber_file=str(file_path),
        metode_ekstraksi=parsing_mode,
        perlu_review=perlu_review,
    )
    db.add(pesanan)
    db.commit()
    db.refresh(pesanan)

    # mapping nama_produk_raw -> produk master (per toko) untuk snapshot harga/admin/PPN
    def _normalize_name(s: Optional[str]) -> str:
        return (s or "").strip().lower()

    product_items = []
    for product in parsed.get("products", []):
        nama_raw = product.get("nama_produk_raw", "")
        variasi_raw = product.get("variasi_raw")
        qty = product.get("qty", 1) or 1

        nama_norm = _normalize_name(nama_raw)
        variasi_norm = _normalize_name(variasi_raw)

        # simple match: prefer exact nama_produk (ilike) within same toko.
        produk_master = (
            db.query(models.Produk)
            .filter(models.Produk.toko_id == toko_id)
            .filter(models.Produk.nama_produk != None)
            .filter(models.Produk.nama_produk.ilike(f"%{nama_norm}%"))
            .order_by(models.Produk.id.desc())
            .first()
        )

        pp_kwargs = {
            "pesanan_id": pesanan.id,
            "produk_id": None,
            "produk_belum_dikenal": False,
            "nama_produk_raw": nama_raw,
            "variasi_raw": variasi_raw,
            "qty": qty,
        }

        if produk_master:
            pp_kwargs["produk_id"] = produk_master.id
            pp_kwargs["harga_beli_snapshot"] = produk_master.harga_beli
            pp_kwargs["harga_jual_snapshot"] = produk_master.harga_jual
        else:
            # Jangan isi snapshot menjadi 0 agar kalkulasi laporan tidak jadi salah.
            # Tandai item bahwa produk belum dikenal sehingga user harus mendaftarkan produk master.
            pp_kwargs["produk_belum_dikenal"] = True
            pp_kwargs["harga_beli_snapshot"] = None
            pp_kwargs["harga_jual_snapshot"] = None


        pp = models.PesananProduk(**pp_kwargs)
        db.add(pp)
        product_items.append({
            "nama_produk_raw": pp.nama_produk_raw,
            "variasi_raw": pp.variasi_raw,
            "qty": pp.qty,
            "produk_id": pp.produk_id,
            "harga_beli_snapshot": pp.harga_beli_snapshot,
            "harga_jual_snapshot": pp.harga_jual_snapshot,
        })
    db.commit()

    return {
        "file": file_path.name,
        "pesanan_id": pesanan.id,
        "parsing_mode": parsing_mode,
        "perlu_review": perlu_review,
        "products": product_items,
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static build (frontend/dist) if present
app.mount("/static", StaticFiles(directory="frontend/dist"), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    html = "<h2>Shopee Resi Manager - Backend running</h2>"
    html += "<p>Open the desktop window (pywebview) to view the frontend.</p>"
    return html


@app.get("/api/stores")
def get_stores():
    db = SessionLocal()
    stores = db.query(models.Toko).all()
    result = [{"id": s.id, "nama_toko": s.nama_toko} for s in stores]
    db.close()
    return {"data": result}


@app.post("/api/stores")
def create_store(payload: StoreCreate):
    db = SessionLocal()
    store = models.Toko(nama_toko=payload.nama_toko)
    db.add(store)
    db.commit()
    db.refresh(store)
    db.close()
    return {"status": "ok", "data": {"id": store.id, "nama_toko": store.nama_toko}}


@app.put("/api/stores/{store_id}")
def update_store(store_id: int, payload: StoreUpdate):
    db = SessionLocal()
    store = db.query(models.Toko).filter(models.Toko.id == store_id).first()
    if not store:
        db.close()
        raise HTTPException(status_code=404, detail="Toko tidak ditemukan")
    if payload.nama_toko is not None:
        store.nama_toko = payload.nama_toko
    db.commit()
    db.refresh(store)
    db.close()
    return {"status": "ok", "data": {"id": store.id, "nama_toko": store.nama_toko}}


@app.delete("/api/stores/{store_id}")
def delete_store(store_id: int):
    db = SessionLocal()
    store = db.query(models.Toko).filter(models.Toko.id == store_id).first()
    if not store:
        db.close()
        raise HTTPException(status_code=404, detail="Toko tidak ditemukan")

    has_products = db.query(models.Produk).filter(models.Produk.toko_id == store_id).first() is not None
    has_orders = db.query(models.Pesanan).filter(models.Pesanan.toko_id == store_id).first() is not None
    if has_products or has_orders:
        db.close()
        raise HTTPException(
            status_code=400,
            detail="Toko tidak dapat dihapus karena masih memiliki produk atau pesanan terkait",
        )

    db.delete(store)
    db.commit()
    db.close()
    return {"status": "ok", "message": "Toko berhasil dihapus"}


@app.get("/api/settings")
def get_settings():
    db = SessionLocal()
    retensi_value = _get_setting(db, "retensi_pdf_hari", "30")
    db.close()
    try:
        retensi_int = int(retensi_value) if retensi_value is not None else 30
    except ValueError:
        retensi_int = 30
    return {"data": {"retensi_pdf_hari": retensi_int}}


@app.put("/api/settings")
def update_settings(payload: SettingsPayload):
    db = SessionLocal()
    updated = {}
    if payload.retensi_pdf_hari is not None:
        if payload.retensi_pdf_hari <= 0:
            db.close()
            raise HTTPException(status_code=400, detail="retensi_pdf_hari harus lebih besar dari 0")
        _set_setting(db, "retensi_pdf_hari", str(payload.retensi_pdf_hari))
        updated["retensi_pdf_hari"] = payload.retensi_pdf_hari
    db.close()
    return {"status": "ok", "data": updated}


def _cleanup_old_pdfs():
    db = SessionLocal()
    retention_days = 30
    retensi_value = _get_setting(db, "retensi_pdf_hari", "30")
    try:
        retention_days = int(retensi_value)
    except (TypeError, ValueError):
        retention_days = 30

    cutoff_date = (datetime.utcnow() - timedelta(days=retention_days)).date()
    upload_root = Path("uploads")
    deleted_files = []

    if upload_root.exists():
        for file_path in upload_root.rglob("*.pdf"):
            try:
                modified_date = datetime.fromtimestamp(file_path.stat().st_mtime).date()
            except OSError:
                continue
            if modified_date > cutoff_date:
                continue

            pesanan = db.query(models.Pesanan).filter(models.Pesanan.sumber_file == str(file_path)).first()
            if pesanan and pesanan.perlu_review:
                continue

            try:
                file_path.unlink()
                deleted_files.append(str(file_path))
            except OSError:
                continue

    db.close()
    return deleted_files


@app.post("/api/cleanup")
def cleanup_pdfs():
    deleted_files = _cleanup_old_pdfs()
    return {"status": "ok", "data": {"deleted_files": deleted_files}}


def _get_product_financials(product):
    qty = product.qty or 1
    subtotal_beli = (product.harga_beli_snapshot or 0.0) * qty
    subtotal_jual = (product.harga_jual_snapshot or 0.0) * qty
    admin_pct = 0.0
    ppn_pct = 0.0
    if product.produk:
        admin_pct = product.produk.biaya_admin_persen or 0.0
        ppn_pct = product.produk.ppn_persen or 0.0
    admin_amount = subtotal_jual * (admin_pct / 100)
    ppn_amount = subtotal_jual * (ppn_pct / 100)
    return subtotal_beli, subtotal_jual, admin_amount, ppn_amount, admin_pct, ppn_pct


def _get_order_financials(order):
    total_beli = 0.0
    total_jual = 0.0
    total_admin = 0.0
    total_ppn = 0.0
    for product in order.produk:
        # Jika produk belum dikenal, skip kalkulasi agar tidak merusak laporan.
        if getattr(product, 'produk_belum_dikenal', False):
            continue
        subtotal_beli, subtotal_jual, admin_amount, ppn_amount, _, _ = _get_product_financials(product)
        total_beli += subtotal_beli
        total_jual += subtotal_jual
        total_admin += admin_amount
        total_ppn += ppn_amount

    total_retur = sum((retur.jumlah_potongan or 0.0) for retur in getattr(order, 'retur', []))
    laba_kotor = total_jual - total_beli
    laba_bersih = total_jual - total_beli - total_admin - total_ppn
    laba_bersih_final = laba_bersih - total_retur
    return {
        'total_harga_beli': total_beli,
        'total_harga_jual': total_jual,
        'total_admin': total_admin,
        'total_ppn': total_ppn,
        'laba_kotor': laba_kotor,
        'laba_bersih': laba_bersih,
        'total_retur': total_retur,
        'laba_bersih_final': laba_bersih_final,
    }


def _generate_nota_pdf(order):
    financials = _get_order_financials(order)
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm, topMargin=20*mm, bottomMargin=20*mm)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph('Nota Pesanan', styles['Title']))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f'Toko: {order.toko.nama_toko if order.toko else "-"}', styles['Normal']))
    story.append(Paragraph(f'No Resi: {order.no_resi or "-"}', styles['Normal']))
    story.append(Paragraph(f'No Pesanan: {order.no_pesanan or "-"}', styles['Normal']))
    story.append(Paragraph(f'Tanggal: {order.tanggal_pesanan.isoformat() if order.tanggal_pesanan else "-"}', styles['Normal']))
    story.append(Paragraph(f'Penerima: {order.penerima_nama or "-"}', styles['Normal']))
    story.append(Paragraph(f'Alamat: {order.penerima_alamat or "-"}', styles['Normal']))
    story.append(Paragraph(f'Pengirim: {order.pengirim or "-"}', styles['Normal']))
    story.append(Spacer(1, 12))

    table_data = [[
        'Nama Produk',
        'Variasi',
        'Qty',
        'Harga Beli',
        'Harga Jual',
        'Subtotal',
    ]]
    total_beli = 0.0
    total_jual = 0.0
    total_admin = 0.0
    total_ppn = 0.0

    for product in order.produk:
        hb = product.harga_beli_snapshot or 0.0
        hj = product.harga_jual_snapshot or 0.0
        qty = product.qty or 1
        subtotal = hj * qty
        subtotal_beli = hb * qty
        _, _, admin_amount, ppn_amount, _, _ = _get_product_financials(product)
        total_beli += subtotal_beli
        total_jual += subtotal
        total_admin += admin_amount
        total_ppn += ppn_amount
        table_data.append([
            product.nama_produk_raw or '-',
            product.variasi_raw or '-',
            str(qty),
            f'Rp {hb:,.2f}',
            f'Rp {hj:,.2f}',
            f'Rp {subtotal:,.2f}',
        ])

    table = Table(table_data, hAlign='LEFT', colWidths=[100*mm, 50*mm, 20*mm, 30*mm, 30*mm, 30*mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (3, 0), (-1, -1), 'RIGHT'),
    ]))
    story.append(table)
    story.append(Spacer(1, 12))

    total_margin = total_jual - total_beli
    story.append(Paragraph(f'Total Harga Jual: Rp {total_jual:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Total Harga Beli: Rp {total_beli:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Total Admin: Rp {financials["total_admin"]:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Total PPN: Rp {financials["total_ppn"]:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Potongan Retur: Rp {financials["total_retur"]:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Laba Kotor: Rp {financials["laba_kotor"]:,.2f}', styles['Normal']))
    story.append(Paragraph(f'Laba Bersih: Rp {financials["laba_bersih_final"]:,.2f}', styles['Normal']))

    doc.build(story)
    buffer.seek(0)
    return buffer


@app.get("/api/pesanan/{pesanan_id}/nota")
def get_pesanan_nota(pesanan_id: int):
    db = SessionLocal()
    order = (
        db.query(models.Pesanan)
        .options(joinedload(models.Pesanan.produk), joinedload(models.Pesanan.toko))
        .filter(models.Pesanan.id == pesanan_id)
        .first()
    )
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    pdf_buffer = _generate_nota_pdf(order)
    db.close()
    headers = {"Content-Disposition": f"attachment; filename=nota_{pesanan_id}.pdf"}
    return StreamingResponse(pdf_buffer, media_type="application/pdf", headers=headers)


@app.get("/api/produk")
def get_produk(q: Optional[str] = Query(None), toko_id: Optional[int] = Query(None)):
    db = SessionLocal()
    query = db.query(models.Produk)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                models.Produk.nama_produk.ilike(like),
                models.Produk.variasi.ilike(like),
            )
        )
    if toko_id is not None:
        query = query.filter(models.Produk.toko_id == toko_id)
    products = query.order_by(models.Produk.id.desc()).all()
    result = [
        {
            "id": p.id,
            "toko_id": p.toko_id,
            "nama_produk": p.nama_produk,
            "variasi": p.variasi,
            "harga_beli": p.harga_beli,
            "harga_jual": p.harga_jual,
            "biaya_admin_persen": p.biaya_admin_persen,
            "ppn_persen": p.ppn_persen,
        }
        for p in products
    ]
    db.close()
    return {"data": result}


@app.post("/api/produk")
def create_produk(payload: ProdukCreate):
    db = SessionLocal()
    produk = models.Produk(
        toko_id=payload.toko_id,
        nama_produk=payload.nama_produk,
        variasi=payload.variasi,
        harga_beli=payload.harga_beli,
        harga_jual=payload.harga_jual,
        biaya_admin_persen=payload.biaya_admin_persen,
        ppn_persen=payload.ppn_persen,
    )
    db.add(produk)
    db.commit()
    db.refresh(produk)
    db.close()
    return {"status": "ok", "data": {"id": produk.id}}


@app.put("/api/produk/{produk_id}")
def update_produk(produk_id: int, payload: ProdukUpdate):
    db = SessionLocal()
    produk = db.query(models.Produk).filter(models.Produk.id == produk_id).first()
    if not produk:
        db.close()
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    if payload.nama_produk is not None:
        produk.nama_produk = payload.nama_produk
    if payload.variasi is not None:
        produk.variasi = payload.variasi
    if payload.harga_beli is not None:
        produk.harga_beli = payload.harga_beli
    if payload.harga_jual is not None:
        produk.harga_jual = payload.harga_jual
    if payload.biaya_admin_persen is not None:
        produk.biaya_admin_persen = payload.biaya_admin_persen
    if payload.ppn_persen is not None:
        produk.ppn_persen = payload.ppn_persen
    db.commit()
    db.close()
    return {"status": "ok"}


@app.delete("/api/produk/{produk_id}")
def delete_produk(produk_id: int):
    db = SessionLocal()
    produk = db.query(models.Produk).filter(models.Produk.id == produk_id).first()
    if not produk:
        db.close()
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    db.delete(produk)
    db.commit()
    db.close()
    return {"status": "ok"}


@app.get("/api/laporan")
def get_laporan(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    toko_id: Optional[int] = Query(None),
):
    db = SessionLocal()
    query = db.query(models.Pesanan).options(
        joinedload(models.Pesanan.produk),
        joinedload(models.Pesanan.toko),
        joinedload(models.Pesanan.retur),
    )
    if toko_id is not None:
        query = query.filter(models.Pesanan.toko_id == toko_id)
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            query = query.filter(models.Pesanan.tanggal_pesanan >= start)
        except ValueError:
            db.close()
            raise HTTPException(status_code=400, detail="Format tanggal mulai harus YYYY-MM-DD")
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
            query = query.filter(models.Pesanan.tanggal_pesanan <= end)
        except ValueError:
            db.close()
            raise HTTPException(status_code=400, detail="Format tanggal selesai harus YYYY-MM-DD")
    orders = query.order_by(models.Pesanan.tanggal_pesanan.desc()).all()
    result = []
    for order in orders:
        financials = _get_order_financials(order)
        result.append({
            "id": order.id,
            "toko_nama": order.toko.nama_toko if order.toko else None,
            "no_resi": order.no_resi,
            "no_pesanan": order.no_pesanan,
            "tanggal_pesanan": order.tanggal_pesanan.isoformat() if order.tanggal_pesanan else None,
            "penerima_nama": order.penerima_nama,
            "pengirim": order.pengirim,
            "status": order.status,
            "metode_ekstraksi": order.metode_ekstraksi,
            "perlu_review": order.perlu_review,
            "total_harga_beli": financials["total_harga_beli"],
            "total_harga_jual": financials["total_harga_jual"],
            "total_admin": financials["total_admin"],
            "total_ppn": financials["total_ppn"],
            "laba_kotor": financials["laba_kotor"],
            "laba_bersih": financials["laba_bersih_final"],
            "total_retur": financials["total_retur"],
            "products": [
                {
                    "nama_produk_raw": product.nama_produk_raw,
                    "variasi_raw": product.variasi_raw,
                    "qty": product.qty,
                    "harga_beli": product.harga_beli_snapshot,
                    "harga_jual": product.harga_jual_snapshot,
                    "produk_belum_dikenal": getattr(product, 'produk_belum_dikenal', False),
                }
                for product in order.produk
            ]
        })
    db.close()
    return {"data": result}


@app.get("/api/pesanan")
def get_pesanan(
    q: Optional[str] = Query(None),
    toko_id: Optional[int] = Query(None),
    review_only: bool = Query(False),
):
    db = SessionLocal()
    query = db.query(models.Pesanan).options(
        joinedload(models.Pesanan.produk).joinedload(models.PesananProduk.produk),
        joinedload(models.Pesanan.toko),
        joinedload(models.Pesanan.retur),
    )
    if toko_id is not None:
        query = query.filter(models.Pesanan.toko_id == toko_id)
    if review_only:
        query = query.filter(models.Pesanan.perlu_review == True)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                models.Pesanan.no_resi.ilike(like),
                models.Pesanan.no_pesanan.ilike(like),
                models.Pesanan.penerima_nama.ilike(like),
                models.Pesanan.pengirim.ilike(like),
            )
        )
    orders = query.order_by(models.Pesanan.tanggal_pesanan.desc()).all()
    result = []
    for order in orders:
        financials = _get_order_financials(order)
        result.append({
            "id": order.id,
            "toko_id": order.toko_id,
            "toko_nama": order.toko.nama_toko if order.toko else None,
            "no_resi": order.no_resi,
            "no_pesanan": order.no_pesanan,
            "tanggal_pesanan": order.tanggal_pesanan.isoformat() if order.tanggal_pesanan else None,
            "penerima_nama": order.penerima_nama,
            "penerima_alamat": order.penerima_alamat,
            "pengirim": order.pengirim,
            "status": order.status,
            "metode_ekstraksi": order.metode_ekstraksi,
            "perlu_review": order.perlu_review,
            "total_harga_beli": financials["total_harga_beli"],
            "total_harga_jual": financials["total_harga_jual"],
            "total_admin": financials["total_admin"],
            "total_ppn": financials["total_ppn"],
            "laba_kotor": financials["laba_kotor"],
            "laba_bersih": financials["laba_bersih_final"],
            "total_retur": financials["total_retur"],
            "products": [
                {
                    "id": product.id,
                    "nama_produk_raw": product.nama_produk_raw,
                    "variasi_raw": product.variasi_raw,
                    "qty": product.qty,
                    "harga_beli": product.harga_beli_snapshot,
                    "harga_jual": product.harga_jual_snapshot,
                    "produk_belum_dikenal": getattr(product, 'produk_belum_dikenal', False),
                }
                for product in order.produk
            ],
        })
    db.close()
    return {"data": result}


@app.get("/api/laporan/export")
def export_laporan(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    toko_id: Optional[int] = Query(None),
):
    laporan = get_laporan(start_date, end_date, toko_id)["data"]
    rows = []
    for order in laporan:
        for product in order["products"]:
            rows.append({
                "No Resi": order["no_resi"],
                "No Pesanan": order["no_pesanan"],
                "Toko": order["toko_nama"],
                "Tanggal": order["tanggal_pesanan"],
                "Penerima": order["penerima_nama"],
                "Pengirim": order["pengirim"],
                "Status": order["status"],
                "Metode Ekstraksi": order["metode_ekstraksi"],
                "Perlu Review": order["perlu_review"],
                "Total Harga Beli": order["total_harga_beli"],
                "Total Harga Jual": order["total_harga_jual"],
                "Total Admin": order["total_admin"],
                "Total PPN": order["total_ppn"],
                "Total Retur": order["total_retur"],
                "Laba Kotor": order["laba_kotor"],
                "Laba Bersih": order["laba_bersih"],
                "Nama Produk": product["nama_produk_raw"],
                "Variasi": product["variasi_raw"],
                "Qty": product["qty"],
                "Harga Beli": product["harga_beli"],
                "Harga Jual": product["harga_jual"],
            })
    df = pd.DataFrame(rows)
    output = BytesIO()
    df.to_csv(output, index=False)
    output.seek(0)
    headers = {
        "Content-Disposition": "attachment; filename=laporan.csv"
    }
    return StreamingResponse(output, media_type="text/csv", headers=headers)


@app.get("/api/pesanan/{pesanan_id}")
def get_pesanan_by_id(pesanan_id: int):
    db = SessionLocal()
    order = (
        db.query(models.Pesanan)
        .options(
            joinedload(models.Pesanan.produk).joinedload(models.PesananProduk.produk),
            joinedload(models.Pesanan.toko),
            joinedload(models.Pesanan.retur),
        )
        .filter(models.Pesanan.id == pesanan_id)
        .first()
    )
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    financials = _get_order_financials(order)
    result = {
        "id": order.id,
        "toko_id": order.toko_id,
        "toko_nama": order.toko.nama_toko if order.toko else None,
        "no_resi": order.no_resi,
        "no_pesanan": order.no_pesanan,
        "penerima_nama": order.penerima_nama,
        "penerima_alamat": order.penerima_alamat,
        "pengirim": order.pengirim,
        "berat_gram": order.berat_gram,
        "tanggal_pesanan": order.tanggal_pesanan.isoformat() if order.tanggal_pesanan else None,
        "metode_ekstraksi": order.metode_ekstraksi,
        "perlu_review": order.perlu_review,
        "created_at": order.dibuat_pada.isoformat() if order.dibuat_pada else None,
        "total_harga_beli": financials["total_harga_beli"],
        "total_harga_jual": financials["total_harga_jual"],
        "total_admin": financials["total_admin"],
        "total_ppn": financials["total_ppn"],
        "laba_kotor": financials["laba_kotor"],
        "laba_bersih": financials["laba_bersih_final"],
        "total_retur": financials["total_retur"],
        "products": [
            {
                "id": product.id,
                "nama_produk_raw": product.nama_produk_raw,
                "variasi_raw": product.variasi_raw,
                "qty": product.qty,
            }
            for product in order.produk
        ],
        "returns": [
            {
                "id": retur.id,
                "alasan": retur.alasan,
                "jumlah_potongan": retur.jumlah_potongan,
                "tanggal_retur": retur.tanggal_retur.isoformat() if retur.tanggal_retur else None,
            }
            for retur in order.retur
        ],
    }
    db.close()
    return {"data": result}


@app.get("/api/pesanan/{pesanan_id}/retur")
def get_pesanan_retur(pesanan_id: int):
    db = SessionLocal()
    order = db.query(models.Pesanan).filter(models.Pesanan.id == pesanan_id).first()
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")

    returs = db.query(models.Retur).filter(models.Retur.pesanan_id == pesanan_id).order_by(models.Retur.tanggal_retur.desc()).all()
    db.close()
    return {
        "data": [
            {
                "id": retur.id,
                "alasan": retur.alasan,
                "jumlah_potongan": retur.jumlah_potongan,
                "tanggal_retur": retur.tanggal_retur.isoformat() if retur.tanggal_retur else None,
            }
            for retur in returs
        ]
    }


@app.post("/api/pesanan/{pesanan_id}/retur")
def create_pesanan_retur(pesanan_id: int, payload: ReturCreate):
    db = SessionLocal()
    order = db.query(models.Pesanan).filter(models.Pesanan.id == pesanan_id).first()
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")

    jumlah_potongan = payload.jumlah_potongan or 0.0
    if jumlah_potongan < 0:
        db.close()
        raise HTTPException(status_code=400, detail="Jumlah potongan retur tidak boleh negatif")

    retur = models.Retur(
        pesanan_id=pesanan_id,
        alasan=payload.alasan,
        jumlah_potongan=jumlah_potongan,
    )
    db.add(retur)
    db.commit()
    db.refresh(retur)
    db.close()
    return {
        "status": "ok",
        "data": {
            "id": retur.id,
            "alasan": retur.alasan,
            "jumlah_potongan": retur.jumlah_potongan,
            "tanggal_retur": retur.tanggal_retur.isoformat() if retur.tanggal_retur else None,
        },
    }


@app.put("/api/pesanan/{pesanan_id}/retur/{retur_id}")
def update_pesanan_retur(pesanan_id: int, retur_id: int, payload: ReturCreate):
    db = SessionLocal()
    retur = db.query(models.Retur).filter(models.Retur.id == retur_id, models.Retur.pesanan_id == pesanan_id).first()
    if not retur:
        db.close()
        raise HTTPException(status_code=404, detail="Retur tidak ditemukan")

    if payload.alasan is not None:
        retur.alasan = payload.alasan
    if payload.jumlah_potongan is not None:
        if payload.jumlah_potongan < 0:
            db.close()
            raise HTTPException(status_code=400, detail="Jumlah potongan retur tidak boleh negatif")
        retur.jumlah_potongan = payload.jumlah_potongan

    db.commit()
    db.refresh(retur)
    db.close()
    return {
        "status": "ok",
        "data": {
            "id": retur.id,
            "alasan": retur.alasan,
            "jumlah_potongan": retur.jumlah_potongan,
            "tanggal_retur": retur.tanggal_retur.isoformat() if retur.tanggal_retur else None,
        },
    }


@app.delete("/api/pesanan/{pesanan_id}/retur/{retur_id}")
def delete_pesanan_retur(pesanan_id: int, retur_id: int):
    db = SessionLocal()
    retur = db.query(models.Retur).filter(models.Retur.id == retur_id, models.Retur.pesanan_id == pesanan_id).first()
    if not retur:
        db.close()
        raise HTTPException(status_code=404, detail="Retur tidak ditemukan")
    db.delete(retur)
    db.commit()
    db.close()
    return {"status": "ok", "message": "Retur berhasil dihapus"}


@app.get("/api/pesanan/{pesanan_id}/source")
def get_pesanan_source(pesanan_id: int):
    db = SessionLocal()
    order = db.query(models.Pesanan).filter(models.Pesanan.id == pesanan_id).first()
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    if not order.sumber_file:
        db.close()
        raise HTTPException(status_code=404, detail="File sumber tidak tersedia")
    source_path = Path(order.sumber_file)
    if not source_path.exists():
        db.close()
        raise HTTPException(status_code=404, detail="File sumber tidak ditemukan")
    db.close()
    return FileResponse(path=str(source_path), media_type="application/pdf", filename=source_path.name)


@app.put("/api/pesanan/{pesanan_id}")
def update_pesanan(pesanan_id: int, payload: PesananUpdatePayload):
    db = SessionLocal()
    order = db.query(models.Pesanan).filter(models.Pesanan.id == pesanan_id).first()
    if not order:
        db.close()
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")

    if payload.no_resi is not None:
        order.no_resi = payload.no_resi
    if payload.no_pesanan is not None:
        order.no_pesanan = payload.no_pesanan
    if payload.penerima_nama is not None:
        order.penerima_nama = payload.penerima_nama
    if payload.penerima_alamat is not None:
        order.penerima_alamat = payload.penerima_alamat
    if payload.pengirim is not None:
        order.pengirim = payload.pengirim
    if payload.berat_gram is not None:
        order.berat_gram = payload.berat_gram
    if payload.tanggal_pesanan is not None:
        try:
            order.tanggal_pesanan = datetime.strptime(payload.tanggal_pesanan, "%Y-%m-%d").date()
        except ValueError:
            db.close()
            raise HTTPException(status_code=400, detail="Format tanggal harus YYYY-MM-DD")
    if payload.perlu_review is not None:
        order.perlu_review = payload.perlu_review

    if payload.products is not None:
        existing_products = {product.id: product for product in order.produk}
        payload_ids = set()

        for prod_payload in payload.products:
            if prod_payload.id is not None:
                payload_ids.add(prod_payload.id)
                product = existing_products.get(prod_payload.id)
                if not product:
                    continue
                if prod_payload.nama_produk_raw is not None:
                    product.nama_produk_raw = prod_payload.nama_produk_raw
                if prod_payload.variasi_raw is not None:
                    product.variasi_raw = prod_payload.variasi_raw
                if prod_payload.qty is not None:
                    product.qty = prod_payload.qty
            else:
                new_product = models.PesananProduk(
                    pesanan_id=pesanan_id,
                    nama_produk_raw=prod_payload.nama_produk_raw or '',
                    variasi_raw=prod_payload.variasi_raw,
                    qty=prod_payload.qty or 1,
                )
                db.add(new_product)

        # remove products the user deleted from the form
        for existing_id, existing_product in existing_products.items():
            if existing_id not in payload_ids:
                db.delete(existing_product)

    db.commit()
    db.refresh(order)
    db.close()
    return {"status": "ok", "message": "Pesanan berhasil diperbarui."}


@app.post("/api/upload_pdf")
def upload_pdf(toko_id: int = Form(...), files: List[UploadFile] = File(...)):
    upload_root = Path("uploads")
    upload_root.mkdir(parents=True, exist_ok=True)

    if not files:
        raise HTTPException(status_code=400, detail="Tidak ada file yang diunggah")

    results = []
    errors = []
    db = SessionLocal()

    for upload_file in files:
        filename = Path(upload_file.filename).name
        suffix = filename.lower()
        if suffix.endswith(".zip"):
            try:
                saved_zip = _save_uploaded_file(toko_id, upload_file, upload_root)
                with zipfile.ZipFile(saved_zip, "r") as zipf:
                    entries = [info for info in zipf.infolist() if not info.is_dir() and info.filename.lower().endswith(".pdf")]
                    if not entries:
                        errors.append({"file": filename, "message": "Arsip ZIP tidak berisi file PDF."})
                        continue
                    for entry in entries:
                        extracted_name = Path(entry.filename).name
                        extracted_path = saved_zip.parent / f"{Path(extracted_name).stem}_{uuid.uuid4().hex[:8]}{Path(extracted_name).suffix}"
                        with extracted_path.open("wb") as out_file:
                            out_file.write(zipf.read(entry))
                        try:
                            parsed, parsing_mode, perlu_review = _parse_pdf_file(extracted_path)
                            summary = _create_pesanan_record(db, toko_id, parsed, extracted_path, parsing_mode, perlu_review)
                            results.append(summary)
                        except Exception as exc:
                            errors.append({"file": extracted_path.name, "message": str(exc)})
            except zipfile.BadZipFile:
                errors.append({"file": filename, "message": "File ZIP tidak valid."})
            except Exception as exc:
                errors.append({"file": filename, "message": str(exc)})
        elif suffix.endswith(".pdf"):
            try:
                saved_pdf = _save_uploaded_file(toko_id, upload_file, upload_root)
                parsed, parsing_mode, perlu_review = _parse_pdf_file(saved_pdf)
                summary = _create_pesanan_record(db, toko_id, parsed, saved_pdf, parsing_mode, perlu_review)
                results.append(summary)
            except Exception as exc:
                errors.append({"file": filename, "message": str(exc)})
        else:
            errors.append({"file": filename, "message": "Tipe file tidak didukung. Gunakan PDF atau ZIP."})

    db.close()

    status = "ok" if results and not errors else "partial" if results else "error"
    return {"status": status, "results": results, "errors": errors}


scheduler = None

def start_uvicorn():
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


def start_scheduler():
    global scheduler
    if scheduler is not None:
        return scheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(_cleanup_old_pdfs, 'interval', hours=24, next_run_time=datetime.utcnow())
    scheduler.start()
    return scheduler


@app.on_event("startup")
def on_startup():
    models.Base.metadata.create_all(bind=engine)
    start_scheduler()


@app.on_event("shutdown")
def on_shutdown():
    global scheduler
    if scheduler is not None:
        scheduler.shutdown(wait=False)
        scheduler = None


def start_app():
    t = threading.Thread(target=start_uvicorn, daemon=True)
    t.start()
    # open desktop window
    webview.create_window('Shopee Resi Manager', 'http://127.0.0.1:8000')


if __name__ == '__main__':
    start_app()
