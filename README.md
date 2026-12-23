# KOSMATE — Sistem Manajemen Kost (Kos Harmoni Malang)

Database Technology Final Project (`COMP6852004`) — Relational Database Design (UNF → 3NF / BCNF), SQL Implementation, and Lightweight Web Application for Small Medium Business (SMB) Boarding House Management.

## Features
- **Beranda:** Ringkasan pendapatan bulan ini vs target, okupansi kamar, tagihan perlu tindak lanjut (`Terima` / `Ingatkan WA`), dan perbaikan aktif.
- **Denah Kamar:** Grid visual 12 kamar per lantai (Kosong, Terisi, Perbaikan, Booking DP) dengan check-in, booking DP, dan check-out otomatis ke arsip Alumni.
- **Data Penghuni:** Pencarian, pengurutan, kontak darurat orang tua/wali, arsip Alumni, dan ubah paket sewa (`Bulanan` ↔ `Tahunan`).
- **Tagihan & Pembayaran:** Filter status (`Lunas`, `Verifikasi`, `Nunggak`), pengingat WA, kuitansi digital cetak/PDF, biaya tambahan (*add-on*), filter bulan, dan pagination.
- **Perbaikan & Keluhan:** Alur tiket `Menunggu → Diproses → Selesai` lengkap dengan pencatatan biaya perbaikan.
- **Pengumuman:** Broadcast ke semua penghuni atau lantai tertentu + salin cepat ke WhatsApp.
- **Keuangan:** Pemasukan, pengeluaran operasional & perbaikan, laba bersih, hapus rincian, dan export CSV untuk Excel.
- **Panel DB:** 3 Complex Queries (`JOIN` + CTE / Subquery + Aggregate & Window Functions), eksplorasi 12 tabel 3NF/BCNF, dan uji live constraint (`UNIQUE`, `CHECK`, `FOREIGN KEY`).

## Project Structure
```text
kosmate-db-project/
├── data/
│   └── kosmate_unf_dataset.csv          # Raw Un-Normalized Form (UNF) dataset
├── sql/
│   ├── 01_ddl.sql                       # 12 normalized 3NF/BCNF tables + constraints
│   ├── 02_dml_seed.sql                  # Sample data (Kos Harmoni Malang)
│   └── 03_complex_queries.sql           # 3 complex analytical SQL queries
├── docs/
│   ├── KOSMATE_Final_Report.md          # Complete 7-chapter academic report
│   └── Presentation_and_Demo_Script.md  # 8-10 min slide outline & demo script
├── web/
│   └── index.html                       # Frontend UI
├── web_app.py                           # PostgreSQL-first web server (SQLite 3 fallback)
├── demo.py                              # CLI verification & query runner
└── .env.example                         # PostgreSQL DATABASE_URL template
```

## Quick Start

### 1. Run with PostgreSQL (Recommended)
Copy `.env.example` to `.env` and set your PostgreSQL `DATABASE_URL` (the app automatically creates the `kosmate` database and initializes all 12 tables if they do not exist yet):
```bash
cp .env.example .env
# Edit .env with your PostgreSQL DATABASE_URL
.venv/bin/python web_app.py
```

### 2. Run Locally Without PostgreSQL Setup (SQLite 3 Fallback)
```bash
python3 web_app.py
```
Then open **http://127.0.0.1:8000** in your browser.

### 3. CLI SQL Verification Demo
```bash
python3 demo.py
```

## 4. Video Demonstrasi
https://youtu.be/hv0DVurIxxk
