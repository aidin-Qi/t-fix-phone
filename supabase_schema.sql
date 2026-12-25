-- ============================================================================
-- T-FIX PHONE — Skema Database & Storage untuk Supabase Free Tier (PostgreSQL)
-- Salin seluruh isi file ini ke: Supabase Dashboard -> SQL Editor -> Run
-- ============================================================================

-- 1. Tabel Katalog Harga Service
CREATE TABLE IF NOT EXISTS service_catalog (
    id SERIAL PRIMARY KEY,
    brand TEXT NOT NULL,
    device_model TEXT NOT NULL,
    damage_type TEXT NOT NULL,
    price_type TEXT NOT NULL DEFAULT 'pasti',
    estimated_price INTEGER NOT NULL,
    part_cost_est INTEGER NOT NULL DEFAULT 0,
    estimated_duration TEXT NOT NULL DEFAULT '1–2 Jam',
    notes TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 2. Tabel Pengaturan Tampilan Pelanggan (CMS)
CREATE TABLE IF NOT EXISTS site_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 3. Tabel Portofolio Dokumentasi Service
CREATE TABLE IF NOT EXISTS portfolio_items (
    id SERIAL PRIMARY KEY,
    device_model TEXT NOT NULL,
    damage_type TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    before_note TEXT DEFAULT '',
    after_note TEXT DEFAULT '',
    image_url TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 4. Tabel Transaksi & Antrian Service HP
CREATE TABLE IF NOT EXISTS service_transactions (
    id SERIAL PRIMARY KEY,
    queue_code TEXT NOT NULL UNIQUE,
    transaction_date TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    customer_phone TEXT NOT NULL DEFAULT '',
    device_model TEXT NOT NULL,
    damage_type TEXT NOT NULL,
    queue_status TEXT NOT NULL DEFAULT 'Menunggu Antrian',
    sparepart_supplier TEXT NOT NULL DEFAULT 'GMT Alauddin',
    sparepart_cost INTEGER NOT NULL DEFAULT 0,
    service_price INTEGER NOT NULL DEFAULT 0,
    profit INTEGER NOT NULL DEFAULT 0,
    payment_method TEXT NOT NULL DEFAULT 'Tunai',
    payment_status TEXT NOT NULL DEFAULT 'Lunas',
    paid_amount INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 5. Tabel Transaksi Jual Beli Unit (Internal Pembukuan)
CREATE TABLE IF NOT EXISTS unit_trade_transactions (
    id SERIAL PRIMARY KEY,
    transaction_date TEXT NOT NULL,
    unit_name TEXT NOT NULL,
    trade_type TEXT NOT NULL DEFAULT 'Beli & Jual',
    counterparty TEXT DEFAULT '',
    buy_price INTEGER NOT NULL DEFAULT 0,
    sell_price INTEGER NOT NULL DEFAULT 0,
    profit INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Terjual',
    payment_method TEXT NOT NULL DEFAULT 'Transfer',
    notes TEXT DEFAULT '',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 6. Tabel Pengeluaran & Pembelian Barang
CREATE TABLE IF NOT EXISTS operational_expenses (
    id SERIAL PRIMARY KEY,
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL,
    item_name TEXT DEFAULT '',
    device_model TEXT DEFAULT '',
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price INTEGER NOT NULL DEFAULT 0,
    supplier TEXT DEFAULT '',
    description TEXT NOT NULL,
    amount INTEGER NOT NULL DEFAULT 0,
    source_fund TEXT NOT NULL DEFAULT 'Kas Operasional',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 7. Tabel Alokasi Dana Cadangan
CREATE TABLE IF NOT EXISTS reserve_allocations (
    id SERIAL PRIMARY KEY,
    allocation_date TEXT NOT NULL,
    period_label TEXT NOT NULL,
    base_profit INTEGER NOT NULL DEFAULT 0,
    percentage DOUBLE PRECISION NOT NULL DEFAULT 10,
    allocated_amount INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 8. Tabel Jurnal Sparepart Sisa
CREATE TABLE IF NOT EXISTS sparepart_inventory (
    id SERIAL PRIMARY KEY,
    recorded_date TEXT NOT NULL,
    owner_or_ref TEXT DEFAULT '',
    part_name TEXT NOT NULL,
    device_model TEXT NOT NULL,
    cost INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Belum Terpakai',
    notes TEXT DEFAULT '',
    is_deleted INTEGER NOT NULL DEFAULT 0,
    deleted_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 9. Tabel Preset Opsi Barang Pengeluaran
CREATE TABLE IF NOT EXISTS expense_item_presets (
    id SERIAL PRIMARY KEY,
    item_name TEXT NOT NULL UNIQUE,
    default_category TEXT NOT NULL DEFAULT 'Pengadaan Sparepart',
    default_price INTEGER NOT NULL DEFAULT 0,
    is_sparepart INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- 10. Tabel Etalase Jual HP Publik
CREATE TABLE IF NOT EXISTS unit_listings (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    brand TEXT NOT NULL DEFAULT '',
    storage_ram TEXT DEFAULT '',
    condition TEXT NOT NULL DEFAULT 'Second Mulus',
    price INTEGER NOT NULL DEFAULT 0,
    description TEXT DEFAULT '',
    image_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Tersedia',
    created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
);

-- ============================================================================
-- KEAMANAN: Aktifkan Row Level Security (RLS) agar API publik Supabase (anon)
-- tidak dapat mengakses data transaksi secara langsung. Backend Flask memakai
-- koneksi pooler Postgres yang tetap berfungsi normal.
-- ============================================================================
ALTER TABLE service_catalog ENABLE ROW LEVEL SECURITY;
ALTER TABLE site_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE portfolio_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE service_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE unit_trade_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE operational_expenses ENABLE ROW LEVEL SECURITY;
ALTER TABLE reserve_allocations ENABLE ROW LEVEL SECURITY;
ALTER TABLE sparepart_inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE expense_item_presets ENABLE ROW LEVEL SECURITY;
ALTER TABLE unit_listings ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- SUPABASE STORAGE (GRATIS 1 GB): Bucket publik untuk foto upload dari Vercel
-- ============================================================================
INSERT INTO storage.buckets (id, name, public)
VALUES ('tfix-uploads', 'tfix-uploads', true)
ON CONFLICT (id) DO NOTHING;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'storage' AND tablename = 'objects' AND policyname = 'Public Read tfix-uploads'
    ) THEN
        CREATE POLICY "Public Read tfix-uploads"
        ON storage.objects FOR SELECT
        USING (bucket_id = 'tfix-uploads');
    END IF;
END $$;

-- ============================================================================
-- DATA AWAL (Hanya diisi bila tabel masih kosong)
-- ============================================================================
INSERT INTO site_settings (setting_key, setting_value) VALUES
    ('brand_name', 'T-FIX PHONE'),
    ('tagline', 'ANDROID & IPHONE SPECIALIST'),
    ('hero_title', 'Service HP Cepat, Transparan, & Jual Beli Unit Berkualitas.'),
    ('hero_subtitle', 'Cek harga pasti ganti baterai & layar sebelum datang. Untuk kerusakan kecil atau belum pasti, langsung konsultasi gratis via WhatsApp agar tidak salah estimasi.'),
    ('whatsapp_admin', '6289674104388'),
    ('instagram_handle', '@takbir.mdn'),
    ('operating_note', 'Pemesanan sparepart resmi GMT Alauddin • Pembayaran Tunai & QRIS • Cek antrian real-time'),
    ('uncertain_damage_note', 'Kerusakan kecil seperti tombol/fleksibel, speaker, konektor cas, bug software, HP kena air, atau mati total membutuhkan pengecekan teknisi terlebih dahulu. Konsultasikan langsung via WhatsApp agar estimasi akurat.'),
    ('wa_default_message', 'Halo Admin T-FIX PHONE, saya ingin konsultasi service atau jual beli HP.'),
    ('show_calculator', '1'),
    ('show_queue_tracker', '1'),
    ('show_portfolio', '1'),
    ('show_unit_catalog', '1')
ON CONFLICT (setting_key) DO NOTHING;

INSERT INTO expense_item_presets (item_name, default_category, default_price, is_sparepart) VALUES
    ('LCD', 'Pengadaan Sparepart', 120000, 1),
    ('Baterai', 'Pengadaan Sparepart', 125000, 1),
    ('Papan Cas / Subboard', 'Pengadaan Sparepart', 45000, 1),
    ('Tombol / Fleksibel', 'Pengadaan Sparepart', 35000, 1),
    ('Speaker / Buzzer', 'Pengadaan Sparepart', 30000, 1),
    ('Backdoor / Housing', 'Pengadaan Sparepart', 60000, 1),
    ('Tempered Glass / Antigores', 'Pengadaan Sparepart', 15000, 1),
    ('Lem LCD B-7000', 'Alat & Bahan', 25000, 0),
    ('Cairan Pembersih / IPA', 'Alat & Bahan', 20000, 0),
    ('Timah & Flux Solder', 'Alat & Bahan', 35000, 0),
    ('Ongkos Ojek Ambil Sparepart', 'Transport / Operasional', 50000, 0),
    ('Kuota & Listrik', 'Listrik & Kuota', 50000, 0)
ON CONFLICT (item_name) DO NOTHING;
