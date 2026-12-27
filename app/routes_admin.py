import os
import re
import uuid
import secrets
import mimetypes
from urllib import request as urllib_request
from urllib import error as urllib_error
from datetime import datetime
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    current_app,
)
from werkzeug.utils import secure_filename
from .auth import admin_required, is_admin_logged_in
from .db import get_db, rows_to_dicts, get_site_settings, default_site_settings

admin_bp = Blueprint("admin", __name__)

SOFT_DELETE_TABLES = {
    "service_transactions": "Transaksi Service HP",
    "unit_trade_transactions": "Jual Beli HP (Unit)",
    "operational_expenses": "Pengeluaran & Belanja Barang",
    "reserve_allocations": "Alokasi Dana Cadangan",
    "sparepart_inventory": "Jurnal Sparepart Sisa",
}


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def _save_uploaded_image(file_storage):
    """Menyimpan gambar ke Supabase Storage (jika dikonfigurasi) atau folder lokal."""
    if not file_storage or not file_storage.filename:
        return None, None
    if not _allowed_file(file_storage.filename):
        return None, "Format gambar harus PNG, JPG, JPEG, WEBP, atau SVG."
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    safe_name = secure_filename(file_storage.filename)
    if not safe_name or "." not in safe_name:
        safe_name = f"upload.{ext}"
    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"

    supabase_url = current_app.config.get("SUPABASE_URL", "")
    supabase_key = current_app.config.get("SUPABASE_SERVICE_ROLE_KEY", "")
    bucket = current_app.config.get("SUPABASE_STORAGE_BUCKET", "tfix-uploads")

    if supabase_url and supabase_key:
        data_bytes = file_storage.read()
        content_type = file_storage.mimetype or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
        upload_endpoint = f"{supabase_url}/storage/v1/object/{bucket}/{unique_name}"
        upload_headers = {
            "apikey": supabase_key,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        if supabase_key.startswith("eyJ"):
            upload_headers["Authorization"] = f"Bearer {supabase_key}"
        req = urllib_request.Request(
            upload_endpoint,
            data=data_bytes,
            method="POST",
            headers=upload_headers,
        )
        try:
            with urllib_request.urlopen(req, timeout=20) as resp:
                if resp.status not in (200, 201):
                    return None, "Gagal mengunggah foto ke Supabase Storage."
        except urllib_error.HTTPError as exc:
            return None, f"Gagal upload ke Supabase Storage (HTTP {exc.code}). Pastikan bucket '{bucket}' sudah dibuat."
        except Exception:
            return None, "Gagal terhubung ke Supabase Storage."
        return f"{supabase_url}/storage/v1/object/public/{bucket}/{unique_name}", None

    if current_app.config.get("IS_VERCEL"):
        return None, "Upload foto di Vercel membutuhkan SUPABASE_URL dan SUPABASE_SERVICE_ROLE_KEY pada Environment Variables."

    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_name)
    file_storage.save(save_path)
    return f"/static/uploads/{unique_name}", None


def _to_int(val, default=0) -> int:
    try:
        if val is None or val == "":
            return default
        if isinstance(val, str):
            cleaned = re.sub(r"[^\d\-]", "", val)
            return int(cleaned) if cleaned else default
        return int(float(val))
    except (ValueError, TypeError):
        return default


def _to_float(val, default=0.0) -> float:
    try:
        if val is None or val == "":
            return default
        return float(val)
    except (ValueError, TypeError):
        return default


def _format_wa_phone(raw_phone: str) -> str:
    digits = re.sub(r"\D", "", raw_phone or "")
    if not digits:
        return ""
    if digits.startswith("0"):
        return "62" + digits[1:]
    if digits.startswith("8"):
        return "62" + digits
    return digits


def _generate_queue_code(db, tx_date: str) -> str:
    """Membuat kode antrian unik & privat format TFX-YYMM-NNN-XXXX."""
    try:
        dt = datetime.strptime(tx_date, "%Y-%m-%d")
    except ValueError:
        dt = datetime.now()
    prefix = f"TFX-{dt.strftime('%y%m')}-"
    row = db.execute(
        "SELECT queue_code FROM service_transactions WHERE queue_code LIKE ? ORDER BY id DESC LIMIT 1",
        (prefix + "%",),
    ).fetchone()
    next_num = 1
    if row:
        parts = row["queue_code"].split("-")
        if len(parts) >= 3 and parts[2].isdigit():
            next_num = int(parts[2]) + 1
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    pin = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"{prefix}{next_num:03d}-{pin}"


def _soft_delete_row(db, table: str, row_id: int) -> bool:
    if table not in SOFT_DELETE_TABLES:
        return False
    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = db.execute(
        f"UPDATE {table} SET is_deleted = 1, deleted_at = ? WHERE id = ? AND is_deleted = 0",
        (now_ts, row_id),
    )
    db.commit()
    return cur.rowcount > 0


# ==================== AUTHENTICATION ====================

@admin_bp.route("/admin/login", methods=["GET", "POST"])
def login():
    if is_admin_logged_in():
        return redirect(url_for("admin.dashboard"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if (
            username == current_app.config["ADMIN_USERNAME"]
            and password == current_app.config["ADMIN_PASSWORD"]
        ):
            session["admin_authenticated"] = True
            session["admin_username"] = username
            next_url = request.args.get("next") or url_for("admin.dashboard")
            return redirect(next_url)
        error = "Username atau password tidak sesuai."

    settings = get_site_settings(get_db(), current_app.config)
    return render_template(
        "admin_login.html",
        brand_name=settings["brand_name"],
        active_mode=current_app.config.get("ACTIVE_MODE", "all"),
        error=error,
    )


@admin_bp.route("/admin/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


@admin_bp.route("/admin")
@admin_required
def dashboard():
    settings = get_site_settings(get_db(), current_app.config)
    return render_template(
        "admin.html",
        settings=settings,
        brand_name=settings["brand_name"],
        wa_admin=settings["whatsapp_admin"],
        ig_handle=settings["instagram_handle"],
        supplier_default=current_app.config["SUPPLIER_DEFAULT"],
        reserve_default=current_app.config["RESERVE_ALLOCATION_DEFAULT"],
        active_mode=current_app.config.get("ACTIVE_MODE", "all"),
        admin_username=session.get("admin_username", "admin"),
        today=datetime.now().strftime("%Y-%m-%d"),
    )


# ==================== SITE SETTINGS CMS (KONTROL PENUH LAYAR PELANGGAN) ====================

@admin_bp.route("/api/admin/settings", methods=["GET"])
@admin_required
def api_settings_get():
    db = get_db()
    return jsonify({"settings": get_site_settings(db, current_app.config)})


@admin_bp.route("/api/admin/settings", methods=["PUT"])
@admin_required
def api_settings_update():
    data = request.get_json(silent=True) or {}
    db = get_db()
    allowed_keys = set(default_site_settings(current_app.config).keys())

    for key, val in data.items():
        if key not in allowed_keys:
            continue
        clean_val = str(val or "").strip()
        if key == "whatsapp_admin":
            clean_val = _format_wa_phone(clean_val)
            if not clean_val:
                return jsonify({"error": "Nomor WhatsApp Admin tidak valid."}), 400
        elif key == "instagram_handle":
            if clean_val and not clean_val.startswith("@"):
                clean_val = "@" + clean_val
        elif key in ("show_calculator", "show_queue_tracker", "show_portfolio", "show_unit_catalog"):
            clean_val = "1" if str(val).lower() in ("1", "true", "yes", "on") else "0"

        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            """
            INSERT INTO site_settings (setting_key, setting_value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET
              setting_value = excluded.setting_value,
              updated_at = excluded.updated_at
            """,
            (key, clean_val, now_ts),
        )

    db.commit()
    return jsonify({
        "settings": get_site_settings(db, current_app.config),
        "message": "Pengaturan tampilan pelanggan berhasil disimpan dan langsung aktif!",
    })


# ==================== CATALOG CRUD ====================

@admin_bp.route("/api/admin/catalog", methods=["GET"])
@admin_required
def api_catalog_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM service_catalog ORDER BY brand ASC, device_model ASC, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/catalog", methods=["POST"])
@admin_required
def api_catalog_create():
    data = request.get_json(silent=True) or {}
    brand = (data.get("brand") or "").strip()
    device_model = (data.get("device_model") or "").strip()
    damage_type = (data.get("damage_type") or "").strip()
    price_type = (data.get("price_type") or "pasti").strip().lower()
    if price_type not in ("pasti", "konsultasi"):
        price_type = "pasti"
    estimated_price = max(0, _to_int(data.get("estimated_price")))
    part_cost_est = max(0, _to_int(data.get("part_cost_est")))
    estimated_duration = (data.get("estimated_duration") or "1–2 Jam").strip()
    notes = (data.get("notes") or "").strip()
    is_active = 1 if data.get("is_active", True) else 0

    if not brand or not device_model or not damage_type:
        return jsonify({"error": "Merek, Tipe HP, dan Jenis Kerusakan wajib diisi."}), 400
    if price_type == "pasti" and estimated_price <= 0:
        return jsonify({"error": "Untuk Harga Pasti, Estimasi Harga harus lebih dari Rp0."}), 400

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO service_catalog
        (brand, device_model, damage_type, price_type, estimated_price, part_cost_est, estimated_duration, notes, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (brand, device_model, damage_type, price_type, estimated_price, part_cost_est, estimated_duration, notes, is_active),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM service_catalog WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Item katalog berhasil ditambahkan."}), 201


@admin_bp.route("/api/admin/catalog/<int:item_id>", methods=["PUT"])
@admin_required
def api_catalog_update(item_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute("SELECT * FROM service_catalog WHERE id = ?", (item_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Item katalog tidak ditemukan."}), 404

    brand = (data.get("brand") or existing["brand"]).strip()
    device_model = (data.get("device_model") or existing["device_model"]).strip()
    damage_type = (data.get("damage_type") or existing["damage_type"]).strip()
    price_type = (data.get("price_type") or existing["price_type"] or "pasti").strip().lower()
    if price_type not in ("pasti", "konsultasi"):
        price_type = "pasti"
    estimated_price = max(0, _to_int(data.get("estimated_price"), existing["estimated_price"]))
    part_cost_est = max(0, _to_int(data.get("part_cost_est"), existing["part_cost_est"]))
    estimated_duration = (data.get("estimated_duration") or existing["estimated_duration"]).strip()
    notes = (data.get("notes") if "notes" in data else existing["notes"] or "").strip()
    is_active = 1 if data.get("is_active", bool(existing["is_active"])) else 0

    if price_type == "pasti" and estimated_price <= 0:
        return jsonify({"error": "Untuk Harga Pasti, Estimasi Harga harus lebih dari Rp0."}), 400

    db.execute(
        """
        UPDATE service_catalog
        SET brand=?, device_model=?, damage_type=?, price_type=?, estimated_price=?, part_cost_est=?,
            estimated_duration=?, notes=?, is_active=?
        WHERE id=?
        """,
        (brand, device_model, damage_type, price_type, estimated_price, part_cost_est, estimated_duration, notes, is_active, item_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM service_catalog WHERE id = ?", (item_id,)).fetchone())
    return jsonify({"item": item, "message": "Harga & katalog berhasil diperbarui."})


@admin_bp.route("/api/admin/catalog/<int:item_id>", methods=["DELETE"])
@admin_required
def api_catalog_delete(item_id):
    db = get_db()
    cur = db.execute("DELETE FROM service_catalog WHERE id = ?", (item_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Item tidak ditemukan."}), 404
    return jsonify({"message": "Item katalog dihapus."})


# ==================== PORTFOLIO CRUD & UPLOAD ====================

@admin_bp.route("/api/admin/portfolio", methods=["GET"])
@admin_required
def api_portfolio_list():
    db = get_db()
    rows = rows_to_dicts(db.execute("SELECT * FROM portfolio_items ORDER BY id DESC").fetchall())
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/portfolio", methods=["POST"])
@admin_required
def api_portfolio_create():
    device_model = (request.form.get("device_model") or "").strip()
    damage_type = (request.form.get("damage_type") or "").strip()
    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    before_note = (request.form.get("before_note") or "").strip()
    after_note = (request.form.get("after_note") or "").strip()

    if not device_model or not damage_type or not title:
        return jsonify({"error": "Tipe HP, Jenis Perbaikan, dan Judul wajib diisi."}), 400

    uploaded_url, err = _save_uploaded_image(request.files.get("photo"))
    if err:
        return jsonify({"error": err}), 400
    image_url = uploaded_url or "/static/uploads/portfolio_redmi13c.svg"

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO portfolio_items
        (device_model, damage_type, title, description, before_note, after_note, image_url)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (device_model, damage_type, title, description or title, before_note, after_note, image_url),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM portfolio_items WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Dokumentasi berhasil diunggah."}), 201


@admin_bp.route("/api/admin/portfolio/<int:item_id>", methods=["DELETE"])
@admin_required
def api_portfolio_delete(item_id):
    db = get_db()
    row = db.execute("SELECT * FROM portfolio_items WHERE id = ?", (item_id,)).fetchone()
    if not row:
        return jsonify({"error": "Dokumentasi tidak ditemukan."}), 404
    db.execute("DELETE FROM portfolio_items WHERE id = ?", (item_id,))
    db.commit()
    return jsonify({"message": "Dokumentasi berhasil dihapus."})


# ==================== ETALASE JUAL HP PUBLIK ====================

@admin_bp.route("/api/admin/unit-listings", methods=["GET"])
@admin_required
def api_unit_listings_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM unit_listings ORDER BY CASE WHEN status = 'Tersedia' THEN 0 ELSE 1 END, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/unit-listings", methods=["POST"])
@admin_required
def api_unit_listings_create():
    title = (request.form.get("title") or "").strip()
    brand = (request.form.get("brand") or "").strip()
    storage_ram = (request.form.get("storage_ram") or "").strip()
    condition = (request.form.get("condition") or "Second Mulus").strip()
    price = max(0, _to_int(request.form.get("price")))
    description = (request.form.get("description") or "").strip()
    status = (request.form.get("status") or "Tersedia").strip()
    if status not in ("Tersedia", "Laku"):
        status = "Tersedia"

    if not title or price <= 0:
        return jsonify({"error": "Nama / Tipe HP dan Harga Jual (> Rp0) wajib diisi."}), 400

    uploaded_url, err = _save_uploaded_image(request.files.get("photo"))
    if err:
        return jsonify({"error": err}), 400
    image_url = uploaded_url or "/static/uploads/portfolio_ip14pm.svg"

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO unit_listings
        (title, brand, storage_ram, condition, price, description, image_url, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, brand, storage_ram, condition, price, description, image_url, status),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM unit_listings WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": f"Unit '{title}' berhasil ditambahkan ke etalase pelanggan."}), 201


@admin_bp.route("/api/admin/unit-listings/<int:listing_id>", methods=["PUT"])
@admin_required
def api_unit_listings_update(listing_id):
    db = get_db()
    existing = db.execute("SELECT * FROM unit_listings WHERE id = ?", (listing_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Data unit HP tidak ditemukan."}), 404

    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        uploaded_url, err = _save_uploaded_image(request.files.get("photo"))
        if err:
            return jsonify({"error": err}), 400
        image_url = uploaded_url or existing["image_url"]
    else:
        data = request.get_json(silent=True) or {}
        image_url = existing["image_url"]

    title = (data.get("title") if "title" in data else existing["title"]).strip()
    brand = (data.get("brand") if "brand" in data else existing["brand"] or "").strip()
    storage_ram = (data.get("storage_ram") if "storage_ram" in data else existing["storage_ram"] or "").strip()
    condition = (data.get("condition") if "condition" in data else existing["condition"] or "Second Mulus").strip()
    price = max(0, _to_int(data.get("price"), existing["price"])) if "price" in data else existing["price"]
    description = (data.get("description") if "description" in data else existing["description"] or "").strip()
    status = (data.get("status") if "status" in data else existing["status"]).strip()
    if status not in ("Tersedia", "Laku"):
        status = existing["status"]

    if not title or price <= 0:
        return jsonify({"error": "Nama / Tipe HP dan Harga Jual (> Rp0) wajib diisi."}), 400

    db.execute(
        """
        UPDATE unit_listings
        SET title=?, brand=?, storage_ram=?, condition=?, price=?, description=?, image_url=?, status=?
        WHERE id=?
        """,
        (title, brand, storage_ram, condition, price, description, image_url, status, listing_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM unit_listings WHERE id = ?", (listing_id,)).fetchone())
    return jsonify({"item": item, "message": f"Etalase '{title}' diperbarui ({status})."})


@admin_bp.route("/api/admin/unit-listings/<int:listing_id>", methods=["DELETE"])
@admin_required
def api_unit_listings_delete(listing_id):
    db = get_db()
    row = db.execute("SELECT * FROM unit_listings WHERE id = ?", (listing_id,)).fetchone()
    if not row:
        return jsonify({"error": "Data unit HP tidak ditemukan."}), 404
    db.execute("DELETE FROM unit_listings WHERE id = ?", (listing_id,))
    db.commit()
    return jsonify({"message": f"Unit '{row['title']}' dihapus dari etalase."})


# ==================== TAB 1: TRANSAKSI SERVICE HP ====================

@admin_bp.route("/api/admin/services", methods=["GET"])
@admin_required
def api_services_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM service_transactions WHERE is_deleted = 0 ORDER BY transaction_date DESC, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/services", methods=["POST"])
@admin_required
def api_services_create():
    data = request.get_json(silent=True) or {}
    tx_date = (data.get("transaction_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    customer_name = (data.get("customer_name") or "").strip()
    customer_phone = _format_wa_phone(data.get("customer_phone") or "")
    device_model = (data.get("device_model") or "").strip()
    damage_type = (data.get("damage_type") or "").strip()
    queue_status = (data.get("queue_status") or "Menunggu Antrian").strip()
    sparepart_supplier = (data.get("sparepart_supplier") or current_app.config["SUPPLIER_DEFAULT"]).strip()
    sparepart_cost = _to_int(data.get("sparepart_cost"))
    service_price = _to_int(data.get("service_price"))
    payment_method = (data.get("payment_method") or "Tunai").strip()
    payment_status = (data.get("payment_status") or "Lunas").strip()
    paid_amount = _to_int(data.get("paid_amount"))
    notes = (data.get("notes") or "").strip()

    if not customer_name or not device_model or not damage_type:
        return jsonify({"error": "Nama Pelanggan, Tipe HP, dan Kerusakan wajib diisi."}), 400
    if sparepart_cost < 0 or service_price < 0 or paid_amount < 0:
        return jsonify({"error": "Nominal harga/modal tidak boleh bernilai negatif."}), 400

    profit = service_price - sparepart_cost
    if payment_status == "Lunas":
        paid_amount = service_price
    elif paid_amount > service_price:
        return jsonify({"error": "Nominal sudah dibayar tidak boleh melebihi Harga Service."}), 400

    db = get_db()
    queue_code = (data.get("queue_code") or "").strip().upper() or _generate_queue_code(db, tx_date)

    cur = db.execute(
        """
        INSERT INTO service_transactions
        (queue_code, transaction_date, customer_name, customer_phone, device_model, damage_type,
         queue_status, sparepart_supplier, sparepart_cost, service_price, profit,
         payment_method, payment_status, paid_amount, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            queue_code, tx_date, customer_name, customer_phone, device_model, damage_type,
            queue_status, sparepart_supplier, sparepart_cost, service_price, profit,
            payment_method, payment_status, paid_amount, notes,
        ),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM service_transactions WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": f"Transaksi service {queue_code} tersimpan."}), 201


@admin_bp.route("/api/admin/services/<int:tx_id>", methods=["PUT"])
@admin_required
def api_services_update(tx_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute(
        "SELECT * FROM service_transactions WHERE id = ? AND is_deleted = 0", (tx_id,)
    ).fetchone()
    if not existing:
        return jsonify({"error": "Transaksi service tidak ditemukan."}), 404

    tx_date = (data.get("transaction_date") or existing["transaction_date"]).strip()
    customer_name = (data.get("customer_name") or existing["customer_name"]).strip()
    customer_phone = (
        _format_wa_phone(data.get("customer_phone"))
        if "customer_phone" in data
        else existing["customer_phone"]
    )
    device_model = (data.get("device_model") or existing["device_model"]).strip()
    damage_type = (data.get("damage_type") or existing["damage_type"]).strip()
    queue_status = (data.get("queue_status") or existing["queue_status"]).strip()
    sparepart_supplier = (data.get("sparepart_supplier") or existing["sparepart_supplier"]).strip()
    payment_status = (data.get("payment_status") or existing["payment_status"]).strip()
    payment_method = (data.get("payment_method") or existing["payment_method"]).strip()
    sparepart_cost = _to_int(data.get("sparepart_cost"), existing["sparepart_cost"])
    service_price = _to_int(data.get("service_price"), existing["service_price"])
    paid_amount = _to_int(data.get("paid_amount"), existing["paid_amount"])
    notes = (data.get("notes") if "notes" in data else existing["notes"] or "").strip()

    if not customer_name or not device_model or not damage_type:
        return jsonify({"error": "Nama Pelanggan, Tipe HP, dan Kerusakan wajib diisi."}), 400
    if sparepart_cost < 0 or service_price < 0 or paid_amount < 0:
        return jsonify({"error": "Nominal tidak boleh bernilai negatif."}), 400

    profit = service_price - sparepart_cost
    if payment_status == "Lunas":
        paid_amount = service_price
    elif paid_amount > service_price:
        return jsonify({"error": "Nominal sudah dibayar tidak boleh melebihi Harga Service."}), 400

    db.execute(
        """
        UPDATE service_transactions
        SET transaction_date=?, customer_name=?, customer_phone=?, device_model=?, damage_type=?,
            queue_status=?, sparepart_supplier=?, sparepart_cost=?, service_price=?, profit=?,
            payment_method=?, payment_status=?, paid_amount=?, notes=?
        WHERE id=?
        """,
        (
            tx_date, customer_name, customer_phone, device_model, damage_type,
            queue_status, sparepart_supplier, sparepart_cost, service_price, profit,
            payment_method, payment_status, paid_amount, notes, tx_id,
        ),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM service_transactions WHERE id = ?", (tx_id,)).fetchone())
    return jsonify({"item": item, "message": f"Transaksi {item['queue_code']} berhasil diperbarui."})


@admin_bp.route("/api/admin/services/<int:tx_id>", methods=["DELETE"])
@admin_required
def api_services_delete(tx_id):
    db = get_db()
    if not _soft_delete_row(db, "service_transactions", tx_id):
        return jsonify({"error": "Transaksi tidak ditemukan."}), 404
    return jsonify({"message": "Transaksi dipindahkan ke Riwayat Terhapus (dapat dipulihkan)."})


# ==================== TAB 2: TRANSAKSI JUAL BELI HP ====================

@admin_bp.route("/api/admin/units", methods=["GET"])
@admin_required
def api_units_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM unit_trade_transactions WHERE is_deleted = 0 ORDER BY transaction_date DESC, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/units", methods=["POST"])
@admin_required
def api_units_create():
    data = request.get_json(silent=True) or {}
    tx_date = (data.get("transaction_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    unit_name = (data.get("unit_name") or "").strip()
    trade_type = (data.get("trade_type") or "Beli & Jual").strip()
    counterparty = (data.get("counterparty") or "").strip()
    buy_price = _to_int(data.get("buy_price"))
    sell_price = _to_int(data.get("sell_price"))
    status = (data.get("status") or ("Terjual" if sell_price > 0 else "Stok Unit")).strip()
    payment_method = (data.get("payment_method") or "Transfer").strip()
    notes = (data.get("notes") or "").strip()

    if not unit_name:
        return jsonify({"error": "Nama Unit HP wajib diisi."}), 400
    if buy_price < 0 or sell_price < 0:
        return jsonify({"error": "Harga beli/jual tidak boleh bernilai negatif."}), 400

    profit = (sell_price - buy_price) if (status == "Terjual" and sell_price > 0) else 0

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO unit_trade_transactions
        (transaction_date, unit_name, trade_type, counterparty, buy_price, sell_price, profit, status, payment_method, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (tx_date, unit_name, trade_type, counterparty, buy_price, sell_price, profit, status, payment_method, notes),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM unit_trade_transactions WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Transaksi jual beli unit tersimpan terpisah."}), 201


@admin_bp.route("/api/admin/units/<int:tx_id>", methods=["PUT"])
@admin_required
def api_units_update(tx_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute(
        "SELECT * FROM unit_trade_transactions WHERE id = ? AND is_deleted = 0", (tx_id,)
    ).fetchone()
    if not existing:
        return jsonify({"error": "Transaksi unit tidak ditemukan."}), 404

    tx_date = (data.get("transaction_date") or existing["transaction_date"]).strip()
    unit_name = (data.get("unit_name") or existing["unit_name"]).strip()
    trade_type = (data.get("trade_type") or existing["trade_type"]).strip()
    counterparty = (data.get("counterparty") if "counterparty" in data else existing["counterparty"] or "").strip()
    buy_price = _to_int(data.get("buy_price"), existing["buy_price"])
    sell_price = _to_int(data.get("sell_price"), existing["sell_price"])
    status = (data.get("status") or existing["status"]).strip()
    payment_method = (data.get("payment_method") or existing["payment_method"]).strip()
    notes = (data.get("notes") if "notes" in data else existing["notes"] or "").strip()

    if not unit_name:
        return jsonify({"error": "Nama Unit HP wajib diisi."}), 400
    if buy_price < 0 or sell_price < 0:
        return jsonify({"error": "Harga beli/jual tidak boleh bernilai negatif."}), 400

    profit = (sell_price - buy_price) if (status == "Terjual" and sell_price > 0) else 0

    db.execute(
        """
        UPDATE unit_trade_transactions
        SET transaction_date=?, unit_name=?, trade_type=?, counterparty=?, buy_price=?,
            sell_price=?, profit=?, status=?, payment_method=?, notes=?
        WHERE id=?
        """,
        (tx_date, unit_name, trade_type, counterparty, buy_price, sell_price, profit, status, payment_method, notes, tx_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM unit_trade_transactions WHERE id = ?", (tx_id,)).fetchone())
    return jsonify({"item": item, "message": "Data jual beli unit berhasil diperbarui."})


@admin_bp.route("/api/admin/units/<int:tx_id>", methods=["DELETE"])
@admin_required
def api_units_delete(tx_id):
    db = get_db()
    if not _soft_delete_row(db, "unit_trade_transactions", tx_id):
        return jsonify({"error": "Data unit tidak ditemukan."}), 404
    return jsonify({"message": "Transaksi unit dipindahkan ke Riwayat Terhapus."})


# ==================== TAB 3: PENGELUARAN BARANG, PRESET OTOMATIS & DANA CADANGAN ====================

@admin_bp.route("/api/admin/expense-presets", methods=["GET"])
@admin_required
def api_expense_presets_list():
    db = get_db()
    presets = rows_to_dicts(
        db.execute("SELECT * FROM expense_item_presets ORDER BY item_name ASC").fetchall()
    )
    devices = [
        r["device_model"]
        for r in db.execute(
            "SELECT DISTINCT device_model FROM service_catalog ORDER BY device_model ASC"
        ).fetchall()
    ]
    return jsonify({"presets": presets, "devices": devices})


@admin_bp.route("/api/admin/expense-presets", methods=["POST"])
@admin_required
def api_expense_presets_create():
    data = request.get_json(silent=True) or {}
    item_name = (data.get("item_name") or "").strip()
    default_category = (data.get("default_category") or "Pengadaan Sparepart").strip()
    default_price = max(0, _to_int(data.get("default_price")))
    is_sparepart = 1 if data.get("is_sparepart", True) else 0

    if not item_name:
        return jsonify({"error": "Nama barang wajib diisi."}), 400

    db = get_db()
    existing = db.execute(
        "SELECT * FROM expense_item_presets WHERE LOWER(item_name) = LOWER(?)", (item_name,)
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE expense_item_presets SET default_category=?, default_price=?, is_sparepart=? WHERE id=?",
            (default_category, default_price, is_sparepart, existing["id"]),
        )
        db.commit()
        preset = dict(db.execute("SELECT * FROM expense_item_presets WHERE id = ?", (existing["id"],)).fetchone())
        return jsonify({"preset": preset, "message": f"Opsi barang '{item_name}' diperbarui."})

    cur = db.execute(
        """
        INSERT INTO expense_item_presets (item_name, default_category, default_price, is_sparepart)
        VALUES (?, ?, ?, ?)
        """,
        (item_name, default_category, default_price, is_sparepart),
    )
    db.commit()
    preset = dict(db.execute("SELECT * FROM expense_item_presets WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"preset": preset, "message": f"'{item_name}' ditambahkan ke opsi otomatis."}), 201


@admin_bp.route("/api/admin/expense-presets/<int:preset_id>", methods=["DELETE"])
@admin_required
def api_expense_presets_delete(preset_id):
    db = get_db()
    cur = db.execute("DELETE FROM expense_item_presets WHERE id = ?", (preset_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Opsi barang tidak ditemukan."}), 404
    return jsonify({"message": "Opsi barang dihapus dari daftar otomatis."})


@admin_bp.route("/api/admin/expenses", methods=["GET"])
@admin_required
def api_expenses_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM operational_expenses WHERE is_deleted = 0 ORDER BY expense_date DESC, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/expenses", methods=["POST"])
@admin_required
def api_expenses_create():
    data = request.get_json(silent=True) or {}
    expense_date = (data.get("expense_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    category = (data.get("category") or "Pengadaan Sparepart").strip()
    item_name = (data.get("item_name") or "").strip()
    device_model = (data.get("device_model") or "").strip()
    quantity = max(1, _to_int(data.get("quantity"), 1))
    unit_price = max(0, _to_int(data.get("unit_price"), 0))
    supplier = (data.get("supplier") or current_app.config["SUPPLIER_DEFAULT"]).strip()
    amount = _to_int(data.get("amount"))
    if amount <= 0 and unit_price > 0:
        amount = quantity * unit_price
    if unit_price <= 0 and amount > 0:
        unit_price = round(amount / quantity)
    description = (data.get("description") or "").strip()
    if not description:
        parts = [p for p in [item_name, device_model] if p]
        description = f"Beli {' '.join(parts)} ({quantity}x)" if parts else ""
    source_fund = (data.get("source_fund") or "Kas Operasional").strip()

    if not description or amount <= 0:
        return jsonify({"error": "Nama Barang/Keterangan dan Nominal (> 0) wajib diisi."}), 400

    db = get_db()
    # Jika admin mencentang simpan opsi otomatis untuk barang baru
    if data.get("save_as_preset") and item_name:
        is_sp = 1 if "Sparepart" in category else 0
        db.execute(
            """
            INSERT INTO expense_item_presets (item_name, default_category, default_price, is_sparepart)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (item_name) DO NOTHING
            """,
            (item_name, category, unit_price or amount, is_sp),
        )

    cur = db.execute(
        """
        INSERT INTO operational_expenses
        (expense_date, category, item_name, device_model, quantity, unit_price, supplier, description, amount, source_fund)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (expense_date, category, item_name, device_model, quantity, unit_price, supplier, description, amount, source_fund),
    )

    # Opsional: masukkan juga ke Jurnal Sparepart Sisa bila membeli stok sparepart
    if data.get("add_to_sparepart") and item_name:
        db.execute(
            """
            INSERT INTO sparepart_inventory
            (recorded_date, owner_or_ref, part_name, device_model, cost, status, notes)
            VALUES (?, ?, ?, ?, ?, 'Belum Terpakai', ?)
            """,
            (
                expense_date,
                supplier or "Stok Toko",
                item_name,
                device_model or "-",
                unit_price or amount,
                f"Dari catatan pembelian ({quantity} pcs): {description}",
            ),
        )

    db.commit()
    item = dict(db.execute("SELECT * FROM operational_expenses WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Catatan pengeluaran/pembelian barang tersimpan."}), 201


@admin_bp.route("/api/admin/expenses/<int:exp_id>", methods=["PUT"])
@admin_required
def api_expenses_update(exp_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute(
        "SELECT * FROM operational_expenses WHERE id = ? AND is_deleted = 0", (exp_id,)
    ).fetchone()
    if not existing:
        return jsonify({"error": "Data pengeluaran tidak ditemukan."}), 404

    expense_date = (data.get("expense_date") or existing["expense_date"]).strip()
    category = (data.get("category") or existing["category"]).strip()
    item_name = (data.get("item_name") if "item_name" in data else existing["item_name"] or "").strip()
    device_model = (data.get("device_model") if "device_model" in data else existing["device_model"] or "").strip()
    quantity = max(1, _to_int(data.get("quantity"), existing["quantity"] or 1))
    unit_price = max(0, _to_int(data.get("unit_price"), existing["unit_price"] or 0))
    supplier = (data.get("supplier") if "supplier" in data else existing["supplier"] or "").strip()
    amount = _to_int(data.get("amount"), existing["amount"])
    if amount <= 0 and unit_price > 0:
        amount = quantity * unit_price
    if unit_price <= 0 and amount > 0:
        unit_price = round(amount / quantity)
    description = (data.get("description") if "description" in data else existing["description"] or "").strip()
    source_fund = (data.get("source_fund") or existing["source_fund"]).strip()

    if not description or amount <= 0:
        return jsonify({"error": "Keterangan dan Nominal (> 0) wajib diisi."}), 400

    db.execute(
        """
        UPDATE operational_expenses
        SET expense_date=?, category=?, item_name=?, device_model=?, quantity=?,
            unit_price=?, supplier=?, description=?, amount=?, source_fund=?
        WHERE id=?
        """,
        (expense_date, category, item_name, device_model, quantity, unit_price, supplier, description, amount, source_fund, exp_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM operational_expenses WHERE id = ?", (exp_id,)).fetchone())
    return jsonify({"item": item, "message": "Catatan pengeluaran berhasil diperbarui."})


@admin_bp.route("/api/admin/expenses/<int:exp_id>", methods=["DELETE"])
@admin_required
def api_expenses_delete(exp_id):
    db = get_db()
    if not _soft_delete_row(db, "operational_expenses", exp_id):
        return jsonify({"error": "Data pengeluaran tidak ditemukan."}), 404
    return jsonify({"message": "Pengeluaran dipindahkan ke Riwayat Terhapus."})


@admin_bp.route("/api/admin/reserves", methods=["GET"])
@admin_required
def api_reserves_list():
    db = get_db()
    rows = rows_to_dicts(
        db.execute(
            "SELECT * FROM reserve_allocations WHERE is_deleted = 0 ORDER BY allocation_date DESC, id DESC"
        ).fetchall()
    )
    return jsonify({"items": rows})


@admin_bp.route("/api/admin/reserves", methods=["POST"])
@admin_required
def api_reserves_create():
    data = request.get_json(silent=True) or {}
    allocation_date = (data.get("allocation_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    period_label = (data.get("period_label") or f"Alokasi {allocation_date}").strip()
    base_profit = max(0, _to_int(data.get("base_profit")))
    percentage = _to_float(data.get("percentage"), current_app.config["RESERVE_ALLOCATION_DEFAULT"])
    allocated_amount = _to_int(data.get("allocated_amount"))
    if allocated_amount <= 0 and base_profit > 0 and percentage > 0:
        allocated_amount = int(round(base_profit * (percentage / 100.0)))
    notes = (data.get("notes") or "").strip()

    if allocated_amount <= 0:
        return jsonify({"error": "Nominal alokasi dana cadangan harus lebih dari 0."}), 400

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO reserve_allocations
        (allocation_date, period_label, base_profit, percentage, allocated_amount, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (allocation_date, period_label, base_profit, percentage, allocated_amount, notes),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM reserve_allocations WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Alokasi dana cadangan berhasil disimpan."}), 201


@admin_bp.route("/api/admin/reserves/<int:res_id>", methods=["PUT"])
@admin_required
def api_reserves_update(res_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute(
        "SELECT * FROM reserve_allocations WHERE id = ? AND is_deleted = 0", (res_id,)
    ).fetchone()
    if not existing:
        return jsonify({"error": "Data alokasi tidak ditemukan."}), 404

    allocation_date = (data.get("allocation_date") or existing["allocation_date"]).strip()
    period_label = (data.get("period_label") or existing["period_label"]).strip()
    base_profit = max(0, _to_int(data.get("base_profit"), existing["base_profit"]))
    percentage = _to_float(data.get("percentage"), existing["percentage"])
    allocated_amount = _to_int(data.get("allocated_amount"))
    if allocated_amount <= 0 and base_profit > 0 and percentage > 0:
        allocated_amount = int(round(base_profit * (percentage / 100.0)))
    if allocated_amount <= 0:
        allocated_amount = existing["allocated_amount"]
    notes = (data.get("notes") if "notes" in data else existing["notes"] or "").strip()

    db.execute(
        """
        UPDATE reserve_allocations
        SET allocation_date=?, period_label=?, base_profit=?, percentage=?, allocated_amount=?, notes=?
        WHERE id=?
        """,
        (allocation_date, period_label, base_profit, percentage, allocated_amount, notes, res_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM reserve_allocations WHERE id = ?", (res_id,)).fetchone())
    return jsonify({"item": item, "message": "Alokasi dana cadangan diperbarui."})


@admin_bp.route("/api/admin/reserves/<int:res_id>", methods=["DELETE"])
@admin_required
def api_reserves_delete(res_id):
    db = get_db()
    if not _soft_delete_row(db, "reserve_allocations", res_id):
        return jsonify({"error": "Data alokasi tidak ditemukan."}), 404
    return jsonify({"message": "Alokasi dana cadangan dipindahkan ke Riwayat Terhapus."})


# ==================== JURNAL BARANG & PAYMENT TERTUNDA ====================

@admin_bp.route("/api/admin/pending", methods=["GET"])
@admin_required
def api_pending_journal():
    db = get_db()
    unpaid_rows = rows_to_dicts(
        db.execute(
            """
            SELECT * FROM service_transactions
            WHERE payment_status != 'Lunas' AND is_deleted = 0
            ORDER BY transaction_date ASC, id ASC
            """
        ).fetchall()
    )
    for r in unpaid_rows:
        r["remaining_due"] = max(0, (r["service_price"] or 0) - (r["paid_amount"] or 0))
        r["wa_phone"] = _format_wa_phone(r.get("customer_phone") or "")

    spareparts = rows_to_dicts(
        db.execute("SELECT * FROM sparepart_inventory WHERE is_deleted = 0 ORDER BY id DESC").fetchall()
    )
    return jsonify({"unpaid_payments": unpaid_rows, "spareparts": spareparts})


@admin_bp.route("/api/admin/spareparts", methods=["POST"])
@admin_required
def api_spareparts_create():
    data = request.get_json(silent=True) or {}
    recorded_date = (data.get("recorded_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    owner_or_ref = (data.get("owner_or_ref") or "Stok Toko").strip()
    part_name = (data.get("part_name") or "").strip()
    device_model = (data.get("device_model") or "").strip()
    cost = max(0, _to_int(data.get("cost")))
    status = (data.get("status") or "Belum Terpakai").strip()
    notes = (data.get("notes") or "").strip()

    if not part_name or not device_model:
        return jsonify({"error": "Nama Sparepart dan Tipe HP wajib diisi."}), 400

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO sparepart_inventory
        (recorded_date, owner_or_ref, part_name, device_model, cost, status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (recorded_date, owner_or_ref, part_name, device_model, cost, status, notes),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM sparepart_inventory WHERE id = ?", (cur.lastrowid,)).fetchone())
    return jsonify({"item": item, "message": "Catatan sparepart tersimpan."}), 201


@admin_bp.route("/api/admin/spareparts/<int:part_id>", methods=["PUT"])
@admin_required
def api_spareparts_update(part_id):
    data = request.get_json(silent=True) or {}
    db = get_db()
    existing = db.execute(
        "SELECT * FROM sparepart_inventory WHERE id = ? AND is_deleted = 0", (part_id,)
    ).fetchone()
    if not existing:
        return jsonify({"error": "Catatan sparepart tidak ditemukan."}), 404

    recorded_date = (data.get("recorded_date") or existing["recorded_date"]).strip()
    owner_or_ref = (data.get("owner_or_ref") if "owner_or_ref" in data else existing["owner_or_ref"] or "").strip()
    part_name = (data.get("part_name") or existing["part_name"]).strip()
    device_model = (data.get("device_model") or existing["device_model"]).strip()
    cost = max(0, _to_int(data.get("cost"), existing["cost"]))
    status = (data.get("status") or existing["status"]).strip()
    notes = (data.get("notes") if "notes" in data else existing["notes"] or "").strip()

    db.execute(
        """
        UPDATE sparepart_inventory
        SET recorded_date=?, owner_or_ref=?, part_name=?, device_model=?, cost=?, status=?, notes=?
        WHERE id=?
        """,
        (recorded_date, owner_or_ref, part_name, device_model, cost, status, notes, part_id),
    )
    db.commit()
    item = dict(db.execute("SELECT * FROM sparepart_inventory WHERE id = ?", (part_id,)).fetchone())
    return jsonify({"item": item, "message": "Catatan sparepart diperbarui."})


@admin_bp.route("/api/admin/spareparts/<int:part_id>", methods=["DELETE"])
@admin_required
def api_spareparts_delete(part_id):
    db = get_db()
    if not _soft_delete_row(db, "sparepart_inventory", part_id):
        return jsonify({"error": "Data sparepart tidak ditemukan."}), 404
    return jsonify({"message": "Catatan sparepart dipindahkan ke Riwayat Terhapus."})


# ==================== RIWAYAT TERHAPUS (ANTI SALAH HAPUS) ====================

@admin_bp.route("/api/admin/trash", methods=["GET"])
@admin_required
def api_trash_list():
    db = get_db()
    trash_items = []

    for r in db.execute(
        "SELECT * FROM service_transactions WHERE is_deleted = 1 ORDER BY deleted_at DESC"
    ).fetchall():
        trash_items.append({
            "table": "service_transactions",
            "category_label": SOFT_DELETE_TABLES["service_transactions"],
            "id": r["id"],
            "title": f"{r['queue_code']} — {r['customer_name']} ({r['device_model']})",
            "amount": r["service_price"],
            "deleted_at": r["deleted_at"],
        })

    for r in db.execute(
        "SELECT * FROM unit_trade_transactions WHERE is_deleted = 1 ORDER BY deleted_at DESC"
    ).fetchall():
        trash_items.append({
            "table": "unit_trade_transactions",
            "category_label": SOFT_DELETE_TABLES["unit_trade_transactions"],
            "id": r["id"],
            "title": f"{r['unit_name']} ({r['trade_type']})",
            "amount": r["sell_price"] or r["buy_price"],
            "deleted_at": r["deleted_at"],
        })

    for r in db.execute(
        "SELECT * FROM operational_expenses WHERE is_deleted = 1 ORDER BY deleted_at DESC"
    ).fetchall():
        trash_items.append({
            "table": "operational_expenses",
            "category_label": SOFT_DELETE_TABLES["operational_expenses"],
            "id": r["id"],
            "title": f"{r['item_name'] or r['category']} — {r['description']}",
            "amount": r["amount"],
            "deleted_at": r["deleted_at"],
        })

    for r in db.execute(
        "SELECT * FROM reserve_allocations WHERE is_deleted = 1 ORDER BY deleted_at DESC"
    ).fetchall():
        trash_items.append({
            "table": "reserve_allocations",
            "category_label": SOFT_DELETE_TABLES["reserve_allocations"],
            "id": r["id"],
            "title": f"{r['period_label']} ({r['percentage']}%)",
            "amount": r["allocated_amount"],
            "deleted_at": r["deleted_at"],
        })

    for r in db.execute(
        "SELECT * FROM sparepart_inventory WHERE is_deleted = 1 ORDER BY deleted_at DESC"
    ).fetchall():
        trash_items.append({
            "table": "sparepart_inventory",
            "category_label": SOFT_DELETE_TABLES["sparepart_inventory"],
            "id": r["id"],
            "title": f"{r['part_name']} {r['device_model']} ({r['owner_or_ref']})",
            "amount": r["cost"],
            "deleted_at": r["deleted_at"],
        })

    return jsonify({"items": trash_items, "count": len(trash_items)})


@admin_bp.route("/api/admin/trash/restore", methods=["POST"])
@admin_required
def api_trash_restore():
    data = request.get_json(silent=True) or {}
    table = (data.get("table") or "").strip()
    row_id = _to_int(data.get("id"))
    if table not in SOFT_DELETE_TABLES or row_id <= 0:
        return jsonify({"error": "Parameter pemulihan tidak valid."}), 400

    db = get_db()
    cur = db.execute(
        f"UPDATE {table} SET is_deleted = 0, deleted_at = NULL WHERE id = ? AND is_deleted = 1",
        (row_id,),
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Data terhapus tidak ditemukan."}), 404
    return jsonify({"message": "Data berhasil dipulihkan ke pembukuan aktif!"})


@admin_bp.route("/api/admin/trash/purge", methods=["DELETE"])
@admin_required
def api_trash_purge():
    data = request.get_json(silent=True) or {}
    table = (data.get("table") or "").strip()
    row_id = _to_int(data.get("id"))
    if table not in SOFT_DELETE_TABLES or row_id <= 0:
        return jsonify({"error": "Parameter hapus permanen tidak valid."}), 400

    db = get_db()
    cur = db.execute(f"DELETE FROM {table} WHERE id = ? AND is_deleted = 1", (row_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Data terhapus tidak ditemukan."}), 404
    return jsonify({"message": "Data dihapus permanen."})


# ==================== LAPORAN & REKAP KEUANGAN OTOMATIS ====================

def _period_key(date_str: str, period: str) -> str:
    try:
        dt = datetime.strptime(date_str[:10], "%Y-%m-%d")
    except ValueError:
        return date_str or "Unknown"
    if period == "daily":
        return dt.strftime("%Y-%m-%d")
    if period == "weekly":
        iso = dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return dt.strftime("%Y-%m")


@admin_bp.route("/api/admin/reports", methods=["GET"])
@admin_required
def api_reports():
    period = (request.args.get("period") or "weekly").strip().lower()
    if period not in {"daily", "weekly", "monthly"}:
        period = "weekly"

    db = get_db()
    services = rows_to_dicts(db.execute("SELECT * FROM service_transactions WHERE is_deleted = 0").fetchall())
    units = rows_to_dicts(db.execute("SELECT * FROM unit_trade_transactions WHERE is_deleted = 0").fetchall())
    expenses = rows_to_dicts(db.execute("SELECT * FROM operational_expenses WHERE is_deleted = 0").fetchall())
    reserves = rows_to_dicts(db.execute("SELECT * FROM reserve_allocations WHERE is_deleted = 0").fetchall())
    spareparts = rows_to_dicts(db.execute("SELECT * FROM sparepart_inventory WHERE is_deleted = 0").fetchall())

    service_revenue = sum(s["service_price"] or 0 for s in services)
    service_sparepart_cost = sum(s["sparepart_cost"] or 0 for s in services)
    service_net_profit = sum(s["profit"] or 0 for s in services)
    pending_receivables = sum(
        max(0, (s["service_price"] or 0) - (s["paid_amount"] or 0))
        for s in services
        if s["payment_status"] != "Lunas"
    )
    pending_count = sum(1 for s in services if s["payment_status"] != "Lunas")

    unit_buy_total = sum(u["buy_price"] or 0 for u in units)
    unit_sell_total = sum(u["sell_price"] or 0 for u in units if u["status"] == "Terjual")
    unit_net_profit = sum(u["profit"] or 0 for u in units if u["status"] == "Terjual")

    op_kas = sum(e["amount"] or 0 for e in expenses if e["source_fund"] != "Dana Cadangan")
    op_reserve = sum(e["amount"] or 0 for e in expenses if e["source_fund"] == "Dana Cadangan")
    op_total = op_kas + op_reserve

    reserve_allocated = sum(r["allocated_amount"] or 0 for r in reserves)
    reserve_balance = reserve_allocated - op_reserve

    unused_part_value = sum(
        p["cost"] or 0 for p in spareparts if p["status"] == "Belum Terpakai"
    )

    buckets = {}

    def ensure_bucket(key):
        if key not in buckets:
            buckets[key] = {
                "period_key": key,
                "service_count": 0,
                "service_revenue": 0,
                "sparepart_cost": 0,
                "service_profit": 0,
                "unit_profit": 0,
                "operational_expense": 0,
                "reserve_allocated": 0,
            }
        return buckets[key]

    for s in services:
        b = ensure_bucket(_period_key(s["transaction_date"], period))
        b["service_count"] += 1
        b["service_revenue"] += s["service_price"] or 0
        b["sparepart_cost"] += s["sparepart_cost"] or 0
        b["service_profit"] += s["profit"] or 0

    for u in units:
        if u["status"] == "Terjual":
            b = ensure_bucket(_period_key(u["transaction_date"], period))
            b["unit_profit"] += u["profit"] or 0

    for e in expenses:
        b = ensure_bucket(_period_key(e["expense_date"], period))
        b["operational_expense"] += e["amount"] or 0

    for r in reserves:
        b = ensure_bucket(_period_key(r["allocation_date"], period))
        b["reserve_allocated"] += r["allocated_amount"] or 0

    breakdown = sorted(buckets.values(), key=lambda x: x["period_key"])
    for b in breakdown:
        b["net_after_ops"] = b["service_profit"] - b["operational_expense"]

    return jsonify(
        {
            "period": period,
            "summary": {
                "service_count": len(services),
                "service_revenue": service_revenue,
                "service_sparepart_cost": service_sparepart_cost,
                "service_net_profit": service_net_profit,
                "unit_buy_total": unit_buy_total,
                "unit_sell_total": unit_sell_total,
                "unit_net_profit": unit_net_profit,
                "operational_expense_kas": op_kas,
                "operational_expense_reserve": op_reserve,
                "operational_expense_total": op_total,
                "reserve_allocated_total": reserve_allocated,
                "reserve_balance": reserve_balance,
                "net_service_after_ops": service_net_profit - op_kas,
                "combined_net_profit": service_net_profit + unit_net_profit - op_kas,
                "pending_receivables": pending_receivables,
                "pending_count": pending_count,
                "unused_part_value": unused_part_value,
            },
            "breakdown": breakdown,
        }
    )
