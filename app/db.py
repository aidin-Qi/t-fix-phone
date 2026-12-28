import os
import re
import sqlite3
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from flask import g, current_app

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None


def _prepare_postgres_dsn(raw_url: str) -> str:
    """Memastikan koneksi PostgreSQL Supabase menggunakan SSL (sslmode=require)."""
    parsed = urlparse(raw_url)
    query = parse_qs(parsed.query)
    if "sslmode" not in query:
        query["sslmode"] = ["require"]
    new_query = urlencode(query, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


class _PgCursorProxy:
    """Pembungkus cursor psycopg agar API-nya seragam dengan sqlite3.Cursor."""

    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _PgConnectionProxy:
    """Pembungkus koneksi psycopg (Supabase) agar mendukung sintaks '?' & lastrowid."""

    is_postgres = True

    def __init__(self, conn):
        self._conn = conn

    @staticmethod
    def _convert_sql(sql: str) -> str:
        return sql.replace("?", "%s")

    @staticmethod
    def _needs_returning_id(sql: str) -> bool:
        stripped = sql.lstrip()
        upper = stripped.upper()
        if not upper.startswith("INSERT INTO "):
            return False
        if "RETURNING" in upper or "ON CONFLICT" in upper:
            return False
        # site_settings menggunakan setting_key sebagai primary key (tanpa kolom id)
        if re.match(r"INSERT\s+INTO\s+site_settings\b", stripped, re.IGNORECASE):
            return False
        return True

    def execute(self, sql: str, params=()):
        pg_sql = self._convert_sql(sql)
        cur = self._conn.cursor()
        if self._needs_returning_id(pg_sql):
            pg_sql_ret = pg_sql.rstrip().rstrip(";") + " RETURNING id"
            cur.execute(pg_sql_ret, params)
            row = cur.fetchone()
            new_id = row["id"] if row else None
            return _PgCursorProxy(cur, lastrowid=new_id)
        cur.execute(pg_sql, params)
        return _PgCursorProxy(cur)

    def executemany(self, sql: str, seq_of_params):
        pg_sql = self._convert_sql(sql)
        cur = self._conn.cursor()
        cur.executemany(pg_sql, seq_of_params)
        return _PgCursorProxy(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _connect_raw(app_config):
    """Membuka koneksi database (Supabase PostgreSQL jika DATABASE_URL diisi, selain itu SQLite)."""
    db_url = (app_config.get("DATABASE_URL") or "").strip()
    if db_url:
        if psycopg is None:
            raise RuntimeError("Paket psycopg[binary] diperlukan untuk koneksi Supabase PostgreSQL.")
        dsn = _prepare_postgres_dsn(db_url)
        conn = psycopg.connect(dsn, sslmode="require", row_factory=dict_row, prepare_threshold=None)
        return _PgConnectionProxy(conn)

    db_path = app_config["DATABASE_PATH"]
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db():
    """Mengambil koneksi database per-request (PostgreSQL/SQLite)."""
    if "db" not in g:
        g.db = _connect_raw(current_app.config)
    return g.db


def close_db(e=None):
    """Menutup koneksi database di akhir request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def rows_to_dicts(rows):
    """Konversi list row (sqlite3.Row / dict) menjadi list dict standar."""
    return [dict(r) for r in rows]


def default_site_settings(app_config=None) -> dict:
    """Nilai default pengaturan tampilan halaman pelanggan."""
    brand = (app_config or {}).get("BRAND_NAME", "T-FIX PHONE")
    wa = (app_config or {}).get("WHATSAPP_ADMIN", "6289674104388")
    ig = (app_config or {}).get("INSTAGRAM_HANDLE", "@takbir.mdn")
    return {
        "brand_name": brand,
        "tagline": "ANDROID & IPHONE SPECIALIST",
        "hero_title": "Service HP Cepat, Transparan, & Jual Beli Unit Berkualitas.",
        "hero_subtitle": "Cek harga pasti ganti baterai & layar sebelum datang. Untuk kerusakan kecil atau belum pasti, langsung konsultasi gratis via WhatsApp agar tidak salah estimasi.",
        "whatsapp_admin": wa,
        "instagram_handle": ig,
        "operating_note": "Pemesanan sparepart resmi GMT Alauddin • Pembayaran Tunai & QRIS • Cek antrian real-time",
        "uncertain_damage_note": "Kerusakan kecil seperti tombol/fleksibel, speaker, konektor cas, bug software, HP kena air, atau mati total membutuhkan pengecekan teknisi terlebih dahulu. Konsultasikan langsung via WhatsApp agar estimasi akurat.",
        "wa_default_message": f"Halo Admin {brand}, saya ingin konsultasi service atau jual beli HP.",
        "show_calculator": "1",
        "show_queue_tracker": "1",
        "show_portfolio": "1",
        "show_unit_catalog": "1",
    }


def get_site_settings(db, app_config=None) -> dict:
    """Mengambil seluruh pengaturan situs dari database dengan fallback default."""
    settings = default_site_settings(app_config)
    rows = db.execute("SELECT setting_key, setting_value FROM site_settings").fetchall()
    for r in rows:
        settings[r["setting_key"]] = r["setting_value"]
    ig = settings.get("instagram_handle", "@takbir.mdn")
    settings["instagram_url"] = f"https://instagram.com/{ig.lstrip('@')}"
    return settings


def _ensure_columns(cur: sqlite3.Cursor, table: str, columns: dict):
    """Menambahkan kolom baru secara aman jika tabel SQLite sudah ada sebelumnya."""
    existing = {row[1] for row in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    for col_name, col_def in columns.items():
        if col_name not in existing:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")


def _init_postgres(app):
    """Inisialisasi skema & data awal aman untuk PostgreSQL (Supabase Free Tier)."""
    conn = _connect_raw(app.config)
    try:
        # Fast-path saat cold start Vercel jika skema & seed sudah siap
        try:
            cnt = conn.execute("SELECT COUNT(*) AS cnt FROM service_catalog").fetchone()["cnt"]
            has_unit_tbl = conn.execute("SELECT to_regclass('public.unit_listings') AS reg").fetchone()["reg"]
            has_unit_cfg = conn.execute(
                "SELECT 1 FROM site_settings WHERE setting_key = 'show_unit_catalog'"
            ).fetchone()
            if cnt > 0 and has_unit_tbl and has_unit_cfg:
                return
        except Exception:
            conn.rollback()

        ddl_statements = [
            """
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
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS site_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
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
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS expense_item_presets (
                id SERIAL PRIMARY KEY,
                item_name TEXT NOT NULL UNIQUE,
                default_category TEXT NOT NULL DEFAULT 'Pengadaan Sparepart',
                default_price INTEGER NOT NULL DEFAULT 0,
                is_sparepart INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT to_char(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
            )
            """,
            """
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
            )
            """,
        ]
        for stmt in ddl_statements:
            conn.execute(stmt)

        existing_catalog = conn.execute("SELECT COUNT(*) AS cnt FROM service_catalog").fetchone()["cnt"]
        if existing_catalog == 0:
            _seed_data(conn)

        _ensure_popular_fixed_prices(conn)

        existing_presets = conn.execute("SELECT COUNT(*) AS cnt FROM expense_item_presets").fetchone()["cnt"]
        if existing_presets == 0:
            _seed_expense_presets(conn)

        for k, v in default_site_settings(app.config).items():
            conn.execute(
                "INSERT INTO site_settings (setting_key, setting_value) VALUES (?, ?) ON CONFLICT (setting_key) DO NOTHING",
                (k, v),
            )

        conn.commit()
    finally:
        conn.close()


def init_db(app):
    """Inisialisasi skema tabel SQLite / PostgreSQL (Supabase), migrasi aman, dan seed data awal."""
    if (app.config.get("DATABASE_URL") or "").strip():
        _init_postgres(app)
        return

    db_path = app.config["DATABASE_PATH"]
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS service_catalog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand TEXT NOT NULL,
            device_model TEXT NOT NULL,
            damage_type TEXT NOT NULL,
            price_type TEXT NOT NULL DEFAULT 'pasti',
            estimated_price INTEGER NOT NULL,
            part_cost_est INTEGER NOT NULL DEFAULT 0,
            estimated_duration TEXT NOT NULL DEFAULT '1–2 Jam',
            notes TEXT DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS site_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS portfolio_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_model TEXT NOT NULL,
            damage_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            before_note TEXT DEFAULT '',
            after_note TEXT DEFAULT '',
            image_url TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS service_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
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
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS unit_trade_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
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
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS operational_expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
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
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS reserve_allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            allocation_date TEXT NOT NULL,
            period_label TEXT NOT NULL,
            base_profit INTEGER NOT NULL DEFAULT 0,
            percentage REAL NOT NULL DEFAULT 10,
            allocated_amount INTEGER NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '',
            is_deleted INTEGER NOT NULL DEFAULT 0,
            deleted_at TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS sparepart_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recorded_date TEXT NOT NULL,
            owner_or_ref TEXT DEFAULT '',
            part_name TEXT NOT NULL,
            device_model TEXT NOT NULL,
            cost INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Belum Terpakai',
            notes TEXT DEFAULT '',
            is_deleted INTEGER NOT NULL DEFAULT 0,
            deleted_at TEXT DEFAULT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS expense_item_presets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL UNIQUE,
            default_category TEXT NOT NULL DEFAULT 'Pengadaan Sparepart',
            default_price INTEGER NOT NULL DEFAULT 0,
            is_sparepart INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS unit_listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            brand TEXT NOT NULL DEFAULT '',
            storage_ram TEXT DEFAULT '',
            condition TEXT NOT NULL DEFAULT 'Second Mulus',
            price INTEGER NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            image_url TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Tersedia',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        """
    )

    soft_delete_cols = {
        "is_deleted": "INTEGER NOT NULL DEFAULT 0",
        "deleted_at": "TEXT DEFAULT NULL",
    }
    for tbl in (
        "service_transactions",
        "unit_trade_transactions",
        "operational_expenses",
        "reserve_allocations",
        "sparepart_inventory",
    ):
        _ensure_columns(cur, tbl, soft_delete_cols)

    _ensure_columns(
        cur,
        "service_catalog",
        {
            "price_type": "TEXT NOT NULL DEFAULT 'pasti'",
        },
    )

    _ensure_columns(
        cur,
        "operational_expenses",
        {
            "item_name": "TEXT DEFAULT ''",
            "device_model": "TEXT DEFAULT ''",
            "quantity": "INTEGER NOT NULL DEFAULT 1",
            "unit_price": "INTEGER NOT NULL DEFAULT 0",
            "supplier": "TEXT DEFAULT ''",
        },
    )

    existing_catalog = cur.execute("SELECT COUNT(*) AS cnt FROM service_catalog").fetchone()["cnt"]
    if existing_catalog == 0:
        _seed_data(cur)

    _ensure_popular_fixed_prices(cur)

    existing_presets = cur.execute("SELECT COUNT(*) AS cnt FROM expense_item_presets").fetchone()["cnt"]
    if existing_presets == 0:
        _seed_expense_presets(cur)

    for k, v in default_site_settings(app.config).items():
        cur.execute(
            "INSERT INTO site_settings (setting_key, setting_value) VALUES (?, ?) ON CONFLICT (setting_key) DO NOTHING",
            (k, v),
        )

    conn.commit()
    conn.close()


def _ensure_popular_fixed_prices(cur):
    """Memastikan tipe HP populer memiliki daftar harga pasti untuk Layar & Baterai."""
    extra_fixed = [
        ("Xiaomi/Redmi", "Redmi 8", "Penggantian LCD", "pasti", 220000, 115000, "1–2 Jam", "LCD fullset baru + pasang rapi"),
        ("Apple", "iPhone 14 Pro Max", "Penggantian LCD", "pasti", 2150000, 1850000, "2–3 Jam", "Layar OLED presisi + pemindahan True Tone"),
        ("Oppo", "Oppo A15", "Baterai", "pasti", 180000, 90000, "1 Jam", "Baterai baru bergaransi"),
        ("Oppo", "Oppo A51", "Baterai", "pasti", 175000, 85000, "1 Jam", "Penggantian baterai baru"),
        ("Oppo", "Oppo A57", "Baterai", "pasti", 185000, 95000, "1 Jam", "Baterai baru bergaransi"),
        ("Vivo", "Vivo Y02", "Baterai", "pasti", 180000, 90000, "1 Jam", "Penggantian baterai baru"),
        ("Vivo", "Vivo Y51", "Baterai", "pasti", 195000, 105000, "1 Jam", "Baterai high-capacity"),
        ("Samsung", "Samsung A04s", "Baterai", "pasti", 200000, 110000, "1 Jam", "Baterai baru bergaransi"),
        ("Realme", "Realme C20", "Penggantian LCD", "pasti", 220000, 115000, "1–2 Jam", "LCD fullset baru + pasang rapi"),
        ("Realme", "Realme C20", "Baterai", "pasti", 180000, 90000, "1 Jam", "Baterai baru siap pakai"),
        ("Realme", "Realme C30s", "Penggantian LCD", "pasti", 225000, 118000, "1–2 Jam", "LCD baru presisi"),
        ("Realme", "Realme C30s", "Baterai", "pasti", 185000, 95000, "1 Jam", "Baterai baru bergaransi"),
    ]
    for brand, dev, dmg, ptype, price, pcost, dur, note in extra_fixed:
        exists = cur.execute(
            "SELECT 1 FROM service_catalog WHERE device_model = ? AND damage_type = ?",
            (dev, dmg),
        ).fetchone()
        if not exists:
            cur.execute(
                """
                INSERT INTO service_catalog
                (brand, device_model, damage_type, price_type, estimated_price, part_cost_est, estimated_duration, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (brand, dev, dmg, ptype, price, pcost, dur, note),
            )
    cur.execute(
        "UPDATE service_catalog SET price_type = 'konsultasi' WHERE damage_type = 'HP Mati Total'"
    )


def _seed_expense_presets(cur):
    """Mengisi opsi otomatis barang yang sering dibeli admin."""
    presets = [
        ("LCD", "Pengadaan Sparepart", 120000, 1),
        ("Baterai", "Pengadaan Sparepart", 125000, 1),
        ("Papan Cas / Subboard", "Pengadaan Sparepart", 45000, 1),
        ("Tombol / Fleksibel", "Pengadaan Sparepart", 35000, 1),
        ("Speaker / Buzzer", "Pengadaan Sparepart", 30000, 1),
        ("Backdoor / Housing", "Pengadaan Sparepart", 60000, 1),
        ("Tempered Glass / Antigores", "Pengadaan Sparepart", 15000, 1),
        ("Lem LCD B-7000", "Alat & Bahan", 25000, 0),
        ("Cairan Pembersih / IPA", "Alat & Bahan", 20000, 0),
        ("Timah & Flux Solder", "Alat & Bahan", 35000, 0),
        ("Ongkos Ojek Ambil Sparepart", "Transport / Operasional", 50000, 0),
        ("Kuota & Listrik", "Listrik & Kuota", 50000, 0),
    ]
    cur.executemany(
        """
        INSERT INTO expense_item_presets
        (item_name, default_category, default_price, is_sparepart)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (item_name) DO NOTHING
        """,
        presets,
    )


def _seed_data(cur):
    """Mengisi data awal realistis berdasarkan operasional T-FIX PHONE."""
    catalog_seed = [
        ("Xiaomi/Redmi", "Redmi 13C", "Penggantian LCD", 230000, 122000, "1–2 Jam", "LCD fullset original/OEM + pasang rapi & lem frame"),
        ("Xiaomi/Redmi", "Redmi 13C", "Baterai", 185000, 95000, "1 Jam", "Baterai baru bergaransi"),
        ("Xiaomi/Redmi", "Redmi 8", "Baterai", 200000, 125000, "1 Jam", "Mengatasi baterai kembung/drop"),
        ("Xiaomi/Redmi", "Redmi 8", "Speaker/Papan Cas", 170000, 85000, "1–2 Jam", "Ganti papan cas / perbaikan sinyal & port USB"),
        ("Apple", "iPhone 14 Pro Max", "Baterai", 420000, 276000, "1–2 Jam", "Baterai high-capacity + cek kesehatan daya"),
        ("Apple", "iPhone 14 Pro", "Penggantian LCD", 1650000, 1400000, "2–3 Jam", "Layar OLED presisi + pemindahan True Tone"),
        ("Apple", "iPhone 14 Pro", "Baterai", 400000, 195000, "1–2 Jam", "Baterai kualitas OEM"),
        ("Apple", "iPhone 13", "Penggantian LCD", 1250000, 980000, "2 Jam", "Layar jernih + pasang waterproof seal"),
        ("Apple", "iPhone 13", "Baterai", 350000, 185000, "1–2 Jam", "Penggantian baterai presisi"),
        ("Apple", "iPhone 11", "Penggantian LCD", 550000, 360000, "1–2 Jam", "LCD Incell/Original quality"),
        ("Apple", "iPhone 11", "Baterai", 280000, 131000, "1 Jam", "Baterai baru siap pakai"),
        ("Apple", "iPhone 11", "HP Mati Total", 450000, 150000, "1–3 Hari", "Diagnosa jalur power IC & pengecekan mesin"),
        ("Oppo", "Oppo A51", "Penggantian LCD", 220000, 140000, "1–2 Jam", "Penggantian LCD baru + bersihkan frame"),
        ("Oppo", "Oppo A15", "Penggantian LCD", 230000, 112000, "1–2 Jam", "LCD presisi + tes sentuh menyeluruh"),
        ("Oppo", "Oppo A57", "Penggantian LCD", 210000, 108000, "1–2 Jam", "LCD & tes kecerahan layar"),
        ("Oppo", "Oppo A57", "Tombol/Fleksibel", 130000, 45000, "1 Jam", "Ganti fleksibel tombol power/volume"),
        ("Vivo", "Vivo Y02", "Penggantian LCD", 220000, 113000, "1–2 Jam", "LCD baru + garansi fungsi sentuh"),
        ("Vivo", "Vivo Y02", "Speaker/Papan Cas", 150000, 14000, "1–2 Jam", "Ganti subboard / papan cas"),
        ("Vivo", "Vivo Y51", "Penggantian LCD", 290000, 187000, "1–2 Jam", "Penggantian LCD presisi"),
        ("Vivo", "Vivo Y51", "Tombol/Fleksibel", 140000, 50000, "1 Jam", "Perbaikan tombol luar & fleksibel on/off"),
        ("Samsung", "Samsung A04s", "Penggantian LCD", 260000, 155000, "1–2 Jam", "LCD fullset + lem presisi"),
        ("Samsung", "Samsung A04s", "Speaker/Papan Cas", 165000, 65000, "1 Jam", "Ganti konektor cas Type-C / speaker"),
        ("Realme", "Realme C20", "Tombol/Fleksibel", 120000, 20000, "1 Jam", "Backdoor & penggantian tombol"),
        ("Realme", "Realme C30s", "Perbaikan Software", 150000, 16000, "1–2 Jam", "Flashing software & perbaikan papan cas"),
        ("Realme", "Realme C30s", "HP Mati Total", 250000, 80000, "1–2 Hari", "Pengecekan jalur tegangan & IC charger"),
    ]
    cur.executemany(
        """
        INSERT INTO service_catalog
        (brand, device_model, damage_type, estimated_price, part_cost_est, estimated_duration, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        catalog_seed,
    )

    portfolio_seed = [
        ("Redmi 13C", "Penggantian LCD", "Ganti LCD Redmi 13C Retak Parah", "Layar awal pecah bergaris dan sentuhan mati total. Dilakukan penggantian LCD fullset dengan hasil warna tajam dan respons sentuh normal 100%.", "Layar retak & blank hitam", "LCD baru jernih, lem presisi, fungsi sentuh normal", "/static/uploads/portfolio_redmi13c.svg"),
        ("iPhone 14 Pro Max", "Baterai", "Penggantian Baterai iPhone 14 Pro Max", "Baterai awal cepat habis dan panas berlebih. Diganti dengan baterai baru berkapasitas optimal dan pengecekan arus pengisian daya.", "Baterai drop & cepat panas", "Daya tahan kembali optimal & pengisian stabil", "/static/uploads/portfolio_ip14pm.svg"),
        ("Oppo A51", "Penggantian LCD", "Restorasi Layar & Frame Oppo A51", "Unit datang dengan LCD pecah sudut kanan. Frame dibersihkan dari sisa lem lama sebelum pemasangan LCD baru agar rapat sempurna.", "LCD pecah & frame renggang", "Layar baru terpasang rapat & tampil mulus", "/static/uploads/portfolio_oppoa51.svg"),
        ("Realme C30s", "Perbaikan Software", "Perbaikan Software & Papan Cas Realme C30s", "HP mengalami bootloop dan tidak bisa mengisi daya. Dilakukan perbaikan sistem software serta penggantian papan cas baru.", "Bootloop & port cas mati", "Sistem booting normal & pengisian daya lancar", "/static/uploads/portfolio_realmec30s.svg"),
    ]
    cur.executemany(
        """
        INSERT INTO portfolio_items
        (device_model, damage_type, title, description, before_note, after_note, image_url)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        portfolio_seed,
    )

    service_tx_seed = [
        ("TFX-2611-001", "2026-11-01", "Alif", "6281234560001", "Redmi 13C", "Penggantian LCD", "Selesai & Siap Diambil", "GMT Alauddin", 122000, 230000, 108000, "QRIS", "Lunas", 230000, "Ganti LCD rapi"),
        ("TFX-2611-002", "2026-11-07", "Jay", "6281234560002", "Realme C30s", "Perbaikan Software", "Selesai & Siap Diambil", "GMT Alauddin", 16000, 150000, 134000, "Tunai", "Lunas", 150000, "Software + papan cas"),
        ("TFX-2611-003", "2026-11-13", "Evi", "6281234560003", "iPhone 14 Pro Max", "Baterai", "Selesai & Siap Diambil", "GMT Alauddin", 276000, 420000, 144000, "QRIS", "Lunas", 420000, "Ganti baterai iP 14 PM"),
        ("TFX-2611-004", "2026-11-18", "Ito", "6281234560004", "Vivo Y02", "Penggantian LCD", "Selesai & Siap Diambil", "GMT Alauddin", 113000, 220000, 107000, "Tunai", "Lunas", 220000, "LCD Vivo Y02"),
        ("TFX-2612-001", "2026-12-01", "Nawang", "6281234560005", "Oppo A51", "Penggantian LCD", "Proses Pengerjaan", "GMT Alauddin", 140000, 220000, 80000, "QRIS", "Belum Lunas", 100000, "DP Rp100.000, sisa Rp120.000 saat ambil"),
        ("TFX-2612-002", "2026-12-02", "Ardan", "6281234560006", "iPhone 13", "Baterai", "Menunggu Sparepart", "GMT Alauddin", 185000, 350000, 165000, "Tunai", "Belum Lunas", 0, "Pesan baterai ke GMT Alauddin"),
        ("TFX-2612-003", "2026-12-03", "Puji", "6281234560007", "Oppo A15", "Penggantian LCD", "Menunggu Antrian", "GMT Alauddin", 112000, 230000, 118000, "Tunai", "Lunas", 230000, "Masuk antrian hari ini"),
    ]
    cur.executemany(
        """
        INSERT INTO service_transactions
        (queue_code, transaction_date, customer_name, customer_phone, device_model, damage_type,
         queue_status, sparepart_supplier, sparepart_cost, service_price, profit,
         payment_method, payment_status, paid_amount, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (queue_code) DO NOTHING
        """,
        service_tx_seed,
    )

    unit_tx_seed = [
        ("2026-11-15", "iPhone 13 128GB", "Beli & Jual", "Ical", 6000000, 7000000, 1000000, "Terjual", "Transfer", "Unit diservis rapi lalu dijual kembali"),
        ("2026-11-25", "iPhone 14 Pro Max", "Beli & Jual", "Khamil", 8500000, 8900000, 400000, "Terjual", "Transfer", "Selisih bersih unit"),
        ("2026-12-01", "Samsung A04s 4/64GB", "Beli Unit", "Supplier Lokal", 950000, 0, 0, "Stok Unit", "Tunai", "Siap dicek & dijual kembali"),
    ]
    cur.executemany(
        """
        INSERT INTO unit_trade_transactions
        (transaction_date, unit_name, trade_type, counterparty, buy_price, sell_price, profit, status, payment_method, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        unit_tx_seed,
    )

    expenses_seed = [
        ("2026-11-24", "Transport / Operasional", "Ongkos Ojek Ambil Sparepart", "", 1, 50000, "Ojek", "Ongkos ojek ambil sparepart ke GMT Alauddin", 50000, "Kas Operasional"),
        ("2026-12-02", "Alat & Bahan", "Lem LCD B-7000", "", 1, 35000, "GMT Alauddin", "Lem LCD B-7000 & cairan pembersih frame", 35000, "Kas Operasional"),
    ]
    cur.executemany(
        """
        INSERT INTO operational_expenses
        (expense_date, category, item_name, device_model, quantity, unit_price, supplier, description, amount, source_fund)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        expenses_seed,
    )

    reserve_seed = [
        ("2026-11-30", "Rekap Bulan November 2026", 497000, 10.0, 49700, "Alokasi 10% profit service untuk dana darurat"),
    ]
    cur.executemany(
        """
        INSERT INTO reserve_allocations
        (allocation_date, period_label, base_profit, percentage, allocated_amount, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        reserve_seed,
    )

    sparepart_seed = [
        ("2026-11-06", "Han", "Baterai", "iPhone SE 2016", 76000, "Belum Terpakai", "Stok sisa pembatalan order"),
        ("2026-11-07", "Stok Toko", "LCD", "iPhone 13 Basic", 276000, "Belum Terpakai", "Cadangan LCD dari GMT Alauddin"),
        ("2026-11-11", "Mar", "LCD", "Vivo Y02", 119000, "Terpakai", "Sudah dipasang ke unit pelanggan"),
    ]
    cur.executemany(
        """
        INSERT INTO sparepart_inventory
        (recorded_date, owner_or_ref, part_name, device_model, cost, status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        sparepart_seed,
    )
