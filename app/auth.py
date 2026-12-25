from functools import wraps
from flask import session, redirect, url_for, request, jsonify


def is_admin_logged_in() -> bool:
    """Memeriksa apakah sesi admin aktif."""
    return bool(session.get("admin_authenticated"))


def admin_required(view_func):
    """Decorator proteksi route halaman dan API khusus admin."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not is_admin_logged_in():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Autentikasi admin diperlukan."}), 401
            return redirect(url_for("admin.login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped
