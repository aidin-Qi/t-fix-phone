# T-FIX PHONE — Aplikasi Web Service & Jual Beli HP

Aplikasi web full-stack ringan dan mobile-first untuk **T-FIX PHONE** (`@takbir.mdn`), dibangun menggunakan **Python Flask + SQLite + HTML/CSS/JS Monokrom**.

## Fitur Utama

### 1. Halaman Publik Pelanggan (Terpisah dari Admin)
- Halaman pelanggan bersih tanpa tautan login admin sehingga pelanggan hanya fokus pada layanan service & jual beli HP.
- **Hero Section & CTA WhatsApp**: Mengarahkan calon pelanggan langsung ke WhatsApp Admin (`6289674104388`).
- **Katalog & Kalkulator Estimasi Harga Service**: Pencarian & filter berdasarkan Merek/Tipe HP dan Jenis Kerusakan (*Penggantian LCD, Baterai, Tombol/Fleksibel, Speaker/Papan Cas, Perbaikan Software, HP Mati Total*). Setiap item dilengkapi tombol **Tanya/Booking via WA** dengan pesan otomatis.
- **Cek Status Antrian Real-Time**: Pelanggan dapat melacak progres perbaikan menggunakan Nomor Antrian (contoh: `TFX-2612-001`) atau Nomor HP.
- **Galeri Dokumentasi (Before–After)**: Menampilkan bukti hasil pengerjaan beserta tautan ke Instagram `@takbir.mdn`.
- **Floating WhatsApp CTA**: Tombol konsultasi cepat yang selalu mudah diakses di perangkat mobile maupun desktop.

### 2. Dashboard Admin Internal (Terpisah & Aman)
- **Autentikasi Admin**: Login berbasis sesi (`/admin/login`).
- **Pembukuan Bisa Diedit Penuh (Full Edit)**: Semua catatan (*Service HP, Jual Beli Unit, Pengeluaran Barang, Alokasi Dana Cadangan, Jurnal Sparepart, Katalog*) memiliki tombol **Edit** lengkap dengan mode edit yang jelas.
- **Anti Salah Input & Anti Salah Hapus**:
  - Preview nominal Rupiah otomatis (`Rp230.000`) di bawah input angka agar tidak salah ketik angka nol.
  - Validasi nominal negatif/lebih bayar serta dialog peringatan bila harga jual/service lebih rendah dari modal.
  - Dialog konfirmasi detail sebelum menghapus data.
  - **Soft Delete & Riwayat Terhapus (Pulihkan 1 Klik)**: Data yang dihapus tidak langsung hilang permanen, melainkan masuk ke tab **6. Riwayat Terhapus** agar bisa dipulihkan jika salah hapus.
- **Catatan Pengeluaran & Pembelian Barang dengan Opsi Otomatis**:
  - Pilihan cepat & autocomplete barang yang sering dibeli (`LCD`, `Baterai`, `Papan Cas / Subboard`, `Lem LCD B-7000`, `Ongkos Ojek`, dll.) lengkap dengan tipe HP, qty, harga satuan, dan total otomatis.
  - Jika barang belum ada di daftar, admin dapat langsung menambahkannya dari form yang sama atau melalui tombol **Kelola Daftar Opsi Barang**, serta mencentang opsi masuk ke **Stok Sparepart**.
- **Kasir & Transaksi Terpisah + Jurnal Tertunda + Laporan Otomatis**:
  - Memisahkan kas **Service HP**, **Jual Beli Unit**, serta **Pengeluaran & Dana Cadangan Darurat**, lengkap dengan **Pengingat WA** untuk payment tertunda dan rekap otomatis **Harian / Mingguan / Bulanan**.

## Cara Menjalankan di Local

### Cara Termudah (Tanpa Ketik Alamat IP — Klik Ganda File)
Cukup klik dua kali salah satu file di folder `tfix-phone-web`:
- **`Buka_Halaman_Pelanggan.bat`** — Menjalankan server pelanggan secara otomatis dan langsung membuka halaman pelanggan di browser.
- **`Buka_Dashboard_Admin.bat`** — Menjalankan server admin secara otomatis dan langsung membuka halaman login admin (`admin` / `tfixadmin`).
- **`Buka_Semua_TFIX_PHONE.bat`** — Membuka halaman pelanggan dan admin sekaligus di tab terpisah.
- **`Hentikan_Server_TFIX_PHONE.bat`** — Menghentikan server lokal yang berjalan di latar belakang.

### Cara Manual via Terminal

Masuk ke folder project:
```bash
cd tfix-phone-web
pip install -r requirements.txt
```

### Opsi A — Jalankan Halaman Pelanggan & Admin Secara Terpisah di 2 Port Berbeda (Direkomendasikan)
Terminal 1 (khusus Pelanggan di port `5000`):
```bash
python run_public.py
```
- Akses Pelanggan: `http://127.0.0.1:5000/`

Terminal 2 (khusus Admin di port `5001`):
```bash
python run_admin.py
```
- Akses Admin: `http://127.0.0.1:5001/admin/login` (default: `admin` / `tfixadmin`)

### Opsi B — Jalankan Satu Server (`APP_MODE=all`)
```bash
python run.py
```
- **Halaman Pelanggan:** `http://127.0.0.1:5000/`
- **Portal Admin (terpisah, tidak ditautkan di halaman pelanggan):** `http://127.0.0.1:5000/admin/login`
