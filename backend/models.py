from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Date
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

Base = declarative_base()


class Toko(Base):
    __tablename__ = 'toko'
    id = Column(Integer, primary_key=True, index=True)
    nama_toko = Column(String, nullable=False)
    dibuat_pada = Column(DateTime, default=datetime.datetime.utcnow)


class Produk(Base):
    __tablename__ = 'produk'
    id = Column(Integer, primary_key=True, index=True)
    toko_id = Column(Integer, ForeignKey('toko.id'), nullable=False)
    nama_produk = Column(String, nullable=False)
    variasi = Column(String)
    harga_beli = Column(Float, default=0)
    harga_jual = Column(Float, default=0)
    biaya_admin_persen = Column(Float, default=0)
    ppn_persen = Column(Float, default=0)
    dibuat_pada = Column(DateTime, default=datetime.datetime.utcnow)
    toko = relationship('Toko')


class Pesanan(Base):
    __tablename__ = 'pesanan'
    id = Column(Integer, primary_key=True, index=True)
    toko_id = Column(Integer, ForeignKey('toko.id'), nullable=False)
    no_resi = Column(String)
    no_pesanan = Column(String)
    penerima_nama = Column(String)
    penerima_alamat = Column(String)
    pengirim = Column(String)
    berat_gram = Column(Float)
    tanggal_pesanan = Column(Date)
    status = Column(String, default='aktif')
    sumber_file = Column(String)
    metode_ekstraksi = Column(String)
    perlu_review = Column(Boolean, default=False)
    dibuat_pada = Column(DateTime, default=datetime.datetime.utcnow)
    toko = relationship('Toko')
    produk = relationship('PesananProduk', back_populates='pesanan')
    retur = relationship('Retur', back_populates='pesanan')


class PesananProduk(Base):
    __tablename__ = 'pesanan_produk'
    id = Column(Integer, primary_key=True, index=True)
    pesanan_id = Column(Integer, ForeignKey('pesanan.id'), nullable=False)
    produk_id = Column(Integer, ForeignKey('produk.id'))
    nama_produk_raw = Column(String, nullable=False)
    variasi_raw = Column(String)
    qty = Column(Integer, default=1)
    harga_beli_snapshot = Column(Float)
    harga_jual_snapshot = Column(Float)
    pesanan = relationship('Pesanan', back_populates='produk')
    produk = relationship('Produk')


class Retur(Base):
    __tablename__ = 'retur'
    id = Column(Integer, primary_key=True, index=True)
    pesanan_id = Column(Integer, ForeignKey('pesanan.id'), nullable=False)
    alasan = Column(String)
    jumlah_potongan = Column(Float, default=0)
    tanggal_retur = Column(Date, default=datetime.date.today)
    pesanan = relationship('Pesanan', back_populates='retur')


class Pengaturan(Base):
    __tablename__ = 'pengaturan'
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, nullable=False)
    value = Column(String)
