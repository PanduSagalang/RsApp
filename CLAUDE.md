# CLAUDE.md — Aplikasi Manajemen Resi & Laporan Penjualan Shopee (Offline Desktop App)

Dokumen ini adalah acuan arsitektur proyek untuk keperluan development (termasuk sebagai konteks untuk AI coding assistant). Berisi: tech stack, penjelasan istilah, arsitektur, skema database, alur eksekusi, dan struktur folder.

---

## 1. Ringkasan Proyek

**Jenis aplikasi:** Desktop app Windows, 100% offline, single-device (1 laptop), tanpa perlu server manual (tidak ada Laragon/XAMPP/ketik perintah start server manual).

**Fungsi utama:**
- Upload resi Shopee (PDF single, PDF hasil scan/foto, atau ZIP berisi banyak PDF).
- Ekstrak data resi otomatis (teks langsung atau via OCR jika hasil scan/foto).
- Kelola banyak toko dalam 1 aplikasi (multi-toko).
- Hitung otomatis HPP, admin, PPN, harga jual → laba bersih & kotor per produk/per pesanan.
- Dashboard laporan dengan filter & pencarian.
- Export CSV (harian/mingguan/bulanan/tahunan).
- Generate nota per pesanan (termasuk penyesuaian retur).
- Edit/hapus pesanan.
- Auto-hapus file PDF asli secara berkala tanpa menghilangkan data rekap yang sudah tersimpan di database.

---

## 2. Tech Stack Terpilih

### Backend
| Komponen | Pilihan | Fungsi |
|---|---|---|
| Bahasa | **Python 3.11+** | Logic utama: parsing, OCR, kalkulasi keuangan. |
| Framework API | **FastAPI** | Menerima request dari frontend (upload, ambil data, hitung, export). |
| Tampilan desktop | **pywebview** | Membungkus frontend (web app) jadi 1 jendela aplikasi desktop asli. |
| Database | **SQLite** (via **SQLAlchemy** ORM) | Database file tunggal, tanpa server DB terpisah. |
| Parsing PDF (text-based) | **pdfplumber** / **PyMuPDF (fitz)** | Ekstrak teks & posisi layout dari PDF resi asli (bukan foto). |
| Konversi PDF → gambar | **pdf2image** (butuh **Poppler**) | Ubah halaman PDF hasil scan/foto jadi gambar sebelum di-OCR. |
| OCR | **Tesseract OCR** (via **pytesseract**) | Membaca teks dari gambar hasil scan/foto resi. |
| Ekstrak ZIP | **zipfile** (built-in) | Ambil semua PDF dari dalam file ZIP. |
| Scheduler | **APScheduler** | Auto-hapus PDF lama secara berkala. |
| Export CSV | **pandas** | Susun & export data ke format CSV rapi. |
| Generate Nota PDF | **ReportLab** / **WeasyPrint** | Membuat file nota PDF per pesanan. |
| Packaging | **PyInstaller** | Bundle seluruh app (backend + frontend build) jadi 1 file `.exe`. |

### Frontend — Framework-based (minim native coding)
| Komponen | Pilihan | Alasan |
|---|---|---|
| Framework UI | **React** (via **Vite**) | Struktur komponen jelas, ekosistem besar, mudah di-maintain dibanding HTML/JS manual. |
| Component Library | **Ant Design (antd)** | Sudah tersedia komponen siap pakai: Table (dengan sorting/filter bawaan), Form, Upload (drag & drop), DatePicker/RangePicker, Modal, Notification — sangat cocok untuk dashboard admin, drastis mengurangi kebutuhan coding UI dari nol. |
| Charting | **@ant-design/charts** (atau **Recharts**) | Komponen chart siap pakai untuk grafik pemasukan/pengeluaran, tinggal masukkan data. |
| State management | **React Query (TanStack Query)** | Mengelola data dari API (fetch, cache, refresh) tanpa perlu nulis logic manual berulang. |
| Styling | Bawaan Ant Design + sedikit **Tailwind CSS** jika perlu penyesuaian kecil | Minim custom CSS manual. |
| Routing | **React Router** | Navigasi antar halaman (Dashboard, Upload, Review, Laporan, Produk, Pengaturan). |

**Prinsip:** semua bagian yang punya alternatif framework/library siap pakai (tabel data, form, upload file, date range picker, grafik, notifikasi) **wajib pakai komponen dari Ant Design**, bukan dibangun manual. Native coding hanya untuk logic yang memang spesifik ke bisnis proses aplikasi ini (mapping produk, kalkulasi, dsb) yang memang tidak ada di library manapun.

### Alur build frontend
Frontend di-build (`npm run build`) menjadi file statis (`dist/`), lalu file statis ini **disajikan oleh FastAPI** sebagai halaman yang dibuka oleh pywebview. Development frontend (dengan hot-reload) dan hasil akhir aplikasi (packaged `.exe`) adalah dua mode berbeda — dijelaskan lebih lanjut di luar dokumen ini.

---

## 3. Penjelasan Istilah

- **FastAPI** — "penerima perintah" di balik layar. Saat user klik tombol di tampilan, FastAPI yang memproses (baca PDF, hitung, simpan data) lalu mengirim hasil balik ke tampilan.
- **pywebview** — bingkai yang membuat halaman web terlihat seperti aplikasi desktop biasa (ada window, taskbar icon), tanpa terlihat sebagai browser.
- **SQLite** — database dalam 1 file (`database.db`), tanpa instalasi software database terpisah.
- **ORM (SQLAlchemy)** — cara menulis perintah database pakai kode Python biasa, tanpa nulis query SQL manual.
- **Tesseract OCR** — mesin pembaca teks dari gambar, dipakai untuk resi hasil foto/scan.
- **Poppler** — komponen pendukung teknis untuk mengubah halaman PDF jadi gambar (dipakai di balik layar, tidak berinteraksi langsung dengan user).
- **PyInstaller** — alat "pembungkus" seluruh aplikasi (backend + frontend) jadi 1 file `.exe`.
- **React** — framework JavaScript untuk membangun tampilan berbasis komponen (potongan UI yang bisa dipakai ulang).
- **Vite** — alat build untuk project React, membuat proses development lebih cepat dan hasil akhir lebih ringan.
- **Ant Design (antd)** — kumpulan komponen UI siap pakai (tabel, form, tombol, dsb) khusus untuk aplikasi bergaya dashboard/admin.
- **Node.js / npm** — runtime & package manager yang dipakai **saat development** untuk menjalankan & build project React. Ini hanya dibutuhkan di komputer developer, **bukan di laptop user akhir** (karena hasil build React sudah berupa file statis yang disajikan lewat FastAPI).

---

## 4. Arsitektur Sistem

```
┌───────────────────────────────────────────────────────────────────┐
│                       APLIKASI DESKTOP (.exe)                     │
│                                                                     │
│  ┌────────────────┐        ┌───────────────────────────────────┐  │
│  │  pywebview      │◄──────►│  Frontend React (hasil build)      │  │
│  │  (Window App)   │  HTTP  │  - Dashboard                        │  │
│  │                 │ lokal  │  - Upload PDF/ZIP (Ant Design)       │  │
│  └────────────────┘        │  - Review & Koreksi Data              │  │
│                              │  - Laporan Keuangan (chart)            │  │
│                              │  - Manajemen Toko & Produk              │  │
│                              └──────────────┬───────────────────────┘  │
│                                             │ REST API (JSON)           │
│                              ┌──────────────▼────────────────────┐     │
│                              │      FastAPI (Backend)              │     │
│                              │  - Endpoint upload                   │     │
│                              │  - Modul parsing PDF/OCR               │     │
│                              │  - Modul kalkulasi keuangan              │     │
│                              │  - Endpoint export CSV/Nota                │     │
│                              │  - APScheduler (auto cleanup)                │     │
│                              │  - Menyajikan static file frontend (dist/)     │     │
│                              └──────────────┬─────────────────────────────┘     │
│                                             │                                    │
│                              ┌──────────────▼──────────────┐                     │
│                              │   SQLite Database (.db)      │                     │
│                              │   (data permanen)             │                     │
│                              └───────────────────────────────┘                    │
│                                                                                    │
│                  ┌─────────────────────────────────┐                              │
│                  │  Folder /uploads (PDF sementara)  │                              │
│                  │  (dihapus otomatis secara berkala) │                              │
│                  └─────────────────────────────────┘                              │
└───────────────────────────────────────────────────────────────────┘
```

Poin penting: folder `/uploads` (file PDF mentah) **terpisah** dari database. Yang dihapus berkala hanya file PDF fisiknya; data yang sudah diekstrak & dikonfirmasi tetap ada di `database.db`.

---

## 5. Skema Database (SQLite)

```sql
-- Tabel Toko
CREATE TABLE toko (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_toko TEXT NOT NULL,
    dibuat_pada DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Tabel Produk Master (harga beli, jual, dll per toko)
CREATE TABLE produk (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    toko_id INTEGER NOT NULL,
    nama_produk TEXT NOT NULL,
    variasi TEXT,
    harga_beli REAL DEFAULT 0,
    harga_jual REAL DEFAULT 0,
    biaya_admin_persen REAL DEFAULT 0,
    ppn_persen REAL DEFAULT 0,
    dibuat_pada DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (toko_id) REFERENCES toko(id)
);

-- Tabel Resi/Pesanan (hasil ekstraksi dari PDF)
CREATE TABLE pesanan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    toko_id INTEGER NOT NULL,
    no_resi TEXT,
    no_pesanan TEXT,
    penerima_nama TEXT,
    penerima_alamat TEXT,
    pengirim TEXT,
    berat_gram REAL,
    tanggal_pesanan DATE,
    status TEXT DEFAULT 'aktif',
    sumber_file TEXT,
    metode_ekstraksi TEXT,
    perlu_review BOOLEAN DEFAULT 0,
    dibuat_pada DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (toko_id) REFERENCES toko(id)
);

-- Tabel Detail Produk per Pesanan
CREATE TABLE pesanan_produk (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pesanan_id INTEGER NOT NULL,
    produk_id INTEGER,
    nama_produk_raw TEXT NOT NULL,
    variasi_raw TEXT,
    qty INTEGER DEFAULT 1,
    harga_beli_snapshot REAL,
    harga_jual_snapshot REAL,
    FOREIGN KEY (pesanan_id) REFERENCES pesanan(id),
    FOREIGN KEY (produk_id) REFERENCES produk(id)
);

-- Tabel Retur
CREATE TABLE retur (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pesanan_id INTEGER NOT NULL,
    alasan TEXT,
    jumlah_potongan REAL DEFAULT 0,
    tanggal_retur DATE DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pesanan_id) REFERENCES pesanan(id)
);

-- Tabel Pengaturan Aplikasi
CREATE TABLE pengaturan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT UNIQUE NOT NULL,
    value TEXT
);
```

**Catatan desain:**
- `pesanan_produk.nama_produk_raw` menyimpan nama persis dari hasil baca resi, terpisah dari `produk.nama_produk` (master), untuk keperluan mapping.
- `harga_beli_snapshot` & `harga_jual_snapshot` disalin saat pesanan dibuat, supaya perubahan harga produk master di masa depan tidak mengubah laporan histori.

---

## 6. Alur Eksekusi Lengkap

### A. Upload & Ekstraksi Data
1. User membuka aplikasi → pywebview membuka window → masuk ke Dashboard React.
2. User pilih/masuk ke salah satu Toko.
3. User upload file (PDF tunggal, beberapa PDF, atau ZIP) lewat komponen Upload Ant Design (drag & drop).
4. Backend menerima file:
   - Jika ZIP → ekstrak semua isi, ambil file `.pdf` di dalamnya.
   - Untuk tiap PDF, cek apakah text-based atau hasil scan/foto (coba ekstrak teks dengan `pdfplumber`; jika hasil kosong/minim → dianggap scan/foto).
5. **Jika text-based:** ekstrak teks langsung, cocokkan pola (regex + posisi layout) untuk No Resi, No Pesanan, Penerima, Alamat, Pengirim, Berat, daftar produk+variasi+qty. `metode_ekstraksi = 'text'`, `perlu_review = 0`.
6. **Jika scan/foto:** convert ke gambar (`pdf2image` + Poppler) → preprocessing (grayscale, kontras, deskew) → OCR (Tesseract) → cocokkan pola teks yang sama. `metode_ekstraksi = 'ocr'`, `perlu_review = 1` (wajib direview).
7. Data tersimpan ke `pesanan` & `pesanan_produk`. File PDF asli disimpan di `/uploads/{toko_id}/{nama_file}`.

### B. Review & Koreksi (khusus hasil OCR)
1. Halaman "Perlu Review" menampilkan daftar pesanan dengan `perlu_review = 1`.
2. Preview PDF/gambar asli di satu sisi, form data hasil OCR (bisa diedit) di sisi lain.
3. User koreksi lalu klik Konfirmasi → `perlu_review = 0`, data masuk ke laporan/dashboard.

### C. Mapping Produk
1. `nama_produk_raw` dicocokkan otomatis ke tabel `produk` berdasarkan kemiripan nama.
2. Cocok → `produk_id` terisi otomatis, harga ter-snapshot.
3. Tidak cocok → masuk ke halaman "Produk Belum Dikenal" untuk didaftarkan (harga beli, jual, admin%, PPN%).

### D. Kalkulasi Keuangan (otomatis)
Per item produk:
```
subtotal_jual    = harga_jual_snapshot * qty
subtotal_beli    = harga_beli_snapshot * qty
potongan_admin   = subtotal_jual * (admin_persen / 100)
potongan_ppn     = subtotal_jual * (ppn_persen / 100)
laba_kotor_item  = subtotal_jual - subtotal_beli
laba_bersih_item = subtotal_jual - subtotal_beli - potongan_admin - potongan_ppn
```
Per pesanan (agregat semua item), lalu jika status = retur:
```
laba_bersih_final = laba_bersih - jumlah_potongan (dari tabel retur)
```

### E. Dashboard, Filter & Pencarian
- Filter: rentang tanggal (custom/harian/mingguan/bulanan/tahunan), nama penerima, no resi, no pesanan, status, toko aktif.
- Pencarian real-time: No Resi / No Pesanan / Nama Penerima.
- Tabel Ant Design menyediakan sorting & pagination bawaan.

### F. Export CSV
1. User pilih rentang/periode di halaman Laporan.
2. Backend (`pandas`) menyusun data sesuai filter.
3. Kolom CSV: No Resi, No Pesanan, Tanggal, Penerima, Produk, Qty, HPP, Harga Jual, Admin, PPN, Laba Bersih, Status.
4. File disimpan lewat dialog "Save As" native (pywebview).

### G. Generate Nota
1. Dari detail pesanan, klik "Cetak Nota".
2. Backend generate PDF (rincian produk, HPP, harga jual, admin, PPN, potongan retur jika ada, total akhir).

### H. Edit & Hapus Pesanan
- Edit → update data, kalkulasi otomatis dihitung ulang.
- Hapus → soft delete (`status = 'dihapus'`), bukan hapus permanen, agar histori & laporan lama tetap konsisten.

### I. Auto-Cleanup PDF
1. APScheduler menjalankan tugas terjadwal.
2. Hapus file di `/uploads` yang: (a) `perlu_review = 0` DAN (b) lebih tua dari `retensi_pdf_hari` (default 30 hari, diatur di halaman Pengaturan).
3. File dengan `perlu_review = 1` tidak pernah dihapus otomatis.
4. Data di database tidak pernah terpengaruh oleh proses ini.

---

## 7. Fitur ↔ Requirement Checklist

| # | Requirement | Modul Terkait |
|---|---|---|
| 1 | Upload PDF/ZIP resi | Endpoint upload + `zipfile` + Ant Design Upload |
| 2 | Baca data resi (no resi, pesanan, penerima, alamat, pengirim, berat, produk) | Modul parsing (`pdfplumber`/OCR) |
| 3 | Dashboard laporan + export CSV rapi | Endpoint laporan + `pandas` + React Table |
| 4 | Multi-toko | Tabel `toko` + context switching di UI |
| 5 | Halaman pemasukan/pengeluaran (HPP, admin, harga jual) | Modul kalkulasi keuangan |
| 6 | Input master produk (harga beli, jual, admin, PPN) | Tabel `produk` + form Ant Design |
| 7 | Kalkulasi otomatis laba per produk/pesanan, total bersih/kotor | Modul kalkulasi keuangan |
| 8 | Filter & pencarian (tanggal, nama, no resi, no pesanan) | Query filter + Ant Design Table/DatePicker |
| 9 | Export laporan per hari/minggu/bulan/tahun | Parameter periode di endpoint export |
| 10 | Nota, retur, edit/hapus pesanan | Tabel `retur` + endpoint nota + endpoint edit/delete |

---

## 8. Struktur Folder Proyek

```
shopee-resi-manager/
├── backend/
│   ├── main.py                 # entry point FastAPI + pywebview
│   ├── database.py             # koneksi & model SQLAlchemy
│   ├── models/                 # definisi tabel (toko, pesanan, produk, dll)
│   ├── routers/                # endpoint: upload.py, laporan.py, produk.py, toko.py
│   ├── services/
│   │   ├── pdf_parser.py       # parsing PDF text-based
│   │   ├── ocr_parser.py       # konversi gambar + Tesseract OCR
│   │   ├── kalkulasi.py        # logic HPP, admin, PPN, laba
│   │   ├── export_csv.py
│   │   └── nota_generator.py
│   ├── scheduler.py             # APScheduler untuk auto-cleanup PDF
│   └── config.py
├── frontend/                    # project React (Vite)
│   ├── src/
│   │   ├── pages/               # Dashboard, Upload, Review, Laporan, Produk, Pengaturan
│   │   ├── components/          # komponen reusable (custom di luar Ant Design)
│   │   ├── api/                 # fungsi pemanggilan REST API ke backend
│   │   └── App.jsx
│   ├── package.json
│   └── vite.config.js
├── uploads/                      # PDF sementara (per toko)
├── database.db                   # SQLite (dibuat otomatis)
├── requirements.txt
└── build.spec                    # konfigurasi PyInstaller
```

---

## 9. Catatan Risiko & Batasan

- **Akurasi OCR untuk foto resi tidak 100%** — kualitas foto (blur, gelap, miring) mempengaruhi hasil. Fitur Review & Koreksi wajib ada, bukan opsional.
- **Format resi Shopee bisa berubah** — pola parsing perlu disesuaikan dengan contoh resi asli, dan mungkin butuh penyesuaian berkala jika Shopee mengubah template.
- **Backup data** — semua data ada di 1 file `database.db`; disarankan ada reminder/fitur backup berkala.
- **Single-device** — aplikasi didesain untuk 1 laptop. Arsitektur berbasis FastAPI tetap memungkinkan pengembangan ke mode multi-device di masa depan bila diperlukan.
