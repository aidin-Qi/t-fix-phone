import re
from flask import Blueprint, render_template, request, jsonify, current_app
from .db import get_db, rows_to_dicts, get_site_settings

public_bp = Blueprint("public", __name__)


def _normalize_phone_variants(raw: str):
    """Membuat variasi nomor HP (08... dan 628...) untuk pencarian antrian."""
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        return []
    variants = {digits}
    if digits.startswith("0"):
        variants.add("62" + digits[1:])
    elif digits.startswith("62"):
        variants.add("0" + digits[2:])
    return list(variants)


def _mask_name(name: str) -> str:
    """Menyamarkan sebagian nama pelanggan di halaman tracking publik."""
    parts = (name or "").strip().split()
    if not parts:
        return "Pelanggan"
    masked = []
    for p in parts:
        if len(p) <= 2:
            masked.append(p[0] + "*")
        else:
            masked.append(p[:2] + "*" * min(4, len(p) - 2))
    return " ".join(masked)


@public_bp.route("/")
def index():
    """Halaman utama customer-facing T-FIX PHONE."""
    db = get_db()
    settings = get_site_settings(db, current_app.config)
    catalog = rows_to_dicts(
        db.execute(
            """
            SELECT * FROM service_catalog
            WHERE is_active = 1
            ORDER BY CASE WHEN price_type = 'pasti' THEN 0 ELSE 1 END,
                     brand ASC, device_model ASC, estimated_price ASC
            """
        ).fetchall()
    )
    portfolio = rows_to_dicts(
        db.execute("SELECT * FROM portfolio_items ORDER BY id DESC").fetchall()
    )
    unit_listings = rows_to_dicts(
        db.execute(
            "SELECT * FROM unit_listings ORDER BY CASE WHEN status = 'Tersedia' THEN 0 ELSE 1 END, id DESC"
        ).fetchall()
    )
    brands = sorted({item["brand"] for item in catalog})
    damage_types = [
        "Penggantian LCD",
        "Baterai",
        "Tombol/Fleksibel",
        "Speaker/Papan Cas",
        "Perbaikan Software",
        "HP Mati Total",
    ]
    return render_template(
        "index.html",
        settings=settings,
        brand_name=settings["brand_name"],
        wa_admin=settings["whatsapp_admin"],
        ig_handle=settings["instagram_handle"],
        ig_url=settings["instagram_url"],
        catalog=catalog,
        portfolio=portfolio,
        unit_listings=unit_listings,
        brands=brands,
        damage_types=damage_types,
    )


@public_bp.route("/api/public/catalog", methods=["GET"])
def api_public_catalog():
    """Endpoint filter & pencarian katalog estimasi harga service."""
    db = get_db()
    brand = (request.args.get("brand") or "").strip()
    device = (request.args.get("device") or "").strip()
    damage = (request.args.get("damage") or "").strip()
    price_type = (request.args.get("price_type") or "").strip()
    q = (request.args.get("q") or "").strip()

    sql = "SELECT * FROM service_catalog WHERE is_active = 1"
    params = []

    if brand and brand != "Semua":
        sql += " AND brand = ?"
        params.append(brand)
    if device and device != "Semua":
        sql += " AND device_model = ?"
        params.append(device)
    if damage and damage != "Semua":
        sql += " AND damage_type = ?"
        params.append(damage)
    if price_type in ("pasti", "konsultasi"):
        sql += " AND price_type = ?"
        params.append(price_type)
    if q:
        sql += " AND (LOWER(device_model) LIKE ? OR LOWER(brand) LIKE ? OR LOWER(damage_type) LIKE ? OR LOWER(notes) LIKE ?)"
        like = f"%{q.lower()}%"
        params.extend([like, like, like, like])

    sql += " ORDER BY brand ASC, device_model ASC, estimated_price ASC"
    items = rows_to_dicts(db.execute(sql, params).fetchall())
    return jsonify({"items": items, "count": len(items)})


@public_bp.route("/api/public/portfolio", methods=["GET"])
def api_public_portfolio():
    """Endpoint daftar dokumentasi portofolio service."""
    db = get_db()
    items = rows_to_dicts(
        db.execute("SELECT * FROM portfolio_items ORDER BY id DESC").fetchall()
    )
    return jsonify({"items": items})


@public_bp.route("/api/public/units", methods=["GET"])
def api_public_units():
    """Endpoint daftar etalase unit HP dijual."""
    db = get_db()
    status = (request.args.get("status") or "").strip()
    sql = "SELECT * FROM unit_listings"
    params = []
    if status in ("Tersedia", "Laku"):
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY CASE WHEN status = 'Tersedia' THEN 0 ELSE 1 END, id DESC"
    items = rows_to_dicts(db.execute(sql, params).fetchall())
    return jsonify({"items": items})


@public_bp.route("/api/public/track", methods=["GET"])
def api_public_track():
    """Endpoint cek status antrian privat: hanya cocok dengan Nomor Antrian persis."""
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"error": "Masukkan Nomor Antrian yang diberikan admin."}), 400

    db = get_db()
    q_upper = query.upper()

    row = db.execute(
        """
        SELECT queue_code, transaction_date, customer_name, device_model, damage_type,
               queue_status, payment_status, service_price, paid_amount, notes
        FROM service_transactions
        WHERE UPPER(queue_code) = ? AND is_deleted = 0
        LIMIT 1
        """,
        (q_upper,),
    ).fetchone()

    results = []
    if row:
        d = dict(row)
        d["customer_display"] = _mask_name(d.pop("customer_name", ""))
        d["remaining_due"] = max(0, (d["service_price"] or 0) - (d["paid_amount"] or 0))
        results.append(d)

    return jsonify({"results": results, "count": len(results)})
