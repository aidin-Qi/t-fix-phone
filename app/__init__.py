import os
import re
from flask import Flask, redirect, url_for, request, jsonify
from .config import Config
from .db import init_db, close_db
from .routes_public import public_bp
from .routes_admin import admin_bp


def create_app(mode: str = None) -> Flask:
    """Factory function membuat aplikasi Flask T-FIX PHONE.

    mode:
      - 'all'    : jalankan halaman pelanggan & halaman admin (terpisah rute, tanpa tautan admin di halaman publik)
      - 'public' : jalankan khusus server halaman pelanggan
      - 'admin'  : jalankan khusus server dashboard admin
    """
    app = Flask(
        __name__,
        template_folder=os.path.join(Config.BASE_DIR, "templates"),
        static_folder=os.path.join(Config.BASE_DIR, "static"),
    )
    app.config.from_object(Config)
    app.config["TEMPLATES_AUTO_RELOAD"] = True

    if not app.config.get("IS_VERCEL"):
        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.config["DB_INIT_ERROR"] = None
    try:
        init_db(app)
    except Exception as exc:
        sanitized = re.sub(r"://[^@]+@", "://***:***@", str(exc))
        app.config["DB_INIT_ERROR"] = f"{type(exc).__name__}: {sanitized}"
    app.teardown_appcontext(close_db)

    @app.route("/api/health")
    def api_health():
        db_mode = "postgres" if app.config.get("DATABASE_URL") else "sqlite"
        if app.config.get("DB_INIT_ERROR"):
            return jsonify({"ok": False, "db": db_mode, "error": app.config["DB_INIT_ERROR"]}), 500
        try:
            from .db import get_db
            conn = get_db()
            row = conn.execute("SELECT COUNT(*) AS cnt FROM service_catalog").fetchone()
            return jsonify({"ok": True, "db": db_mode, "catalog_count": row["cnt"]})
        except Exception as exc:
            sanitized = re.sub(r"://[^@]+@", "://***:***@", str(exc))
            return jsonify({"ok": False, "db": db_mode, "error": f"{type(exc).__name__}: {sanitized}"}), 500

    active_mode = (mode or app.config.get("APP_MODE") or "all").lower()
    app.config["ACTIVE_MODE"] = active_mode

    if active_mode in ("all", "public"):
        app.register_blueprint(public_bp)
    if active_mode in ("all", "admin"):
        app.register_blueprint(admin_bp)
        if active_mode == "admin":
            @app.route("/")
            def admin_root_redirect():
                return redirect(url_for("admin.dashboard"))

    @app.errorhandler(413)
    def handle_file_too_large(err):
        limit_mb = 4 if app.config.get("IS_VERCEL") else 6
        if request.path.startswith("/api/"):
            return jsonify({"error": f"Ukuran file maksimal {limit_mb} MB."}), 413
        return f"Ukuran file melebihi batas maksimal {limit_mb} MB.", 413

    return app
