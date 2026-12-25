import os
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
    init_db(app)
    app.teardown_appcontext(close_db)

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
