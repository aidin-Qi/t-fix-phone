import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _resolve_db_path() -> str:
    raw_path = os.getenv("DATABASE_PATH", "instance/tfix_phone.db")
    if os.getenv("VERCEL") and not os.path.isabs(raw_path):
        return os.path.join("/tmp", os.path.basename(raw_path))
    return raw_path if os.path.isabs(raw_path) else os.path.join(BASE_DIR, raw_path)


class Config:
    """Konfigurasi aplikasi T-FIX PHONE berbasis environment variable."""

    BASE_DIR = BASE_DIR
    IS_VERCEL = bool(os.getenv("VERCEL"))
    BRAND_NAME = os.getenv("BRAND_NAME", "T-FIX PHONE")
    INSTAGRAM_HANDLE = os.getenv("INSTAGRAM_HANDLE", "@takbir.mdn")
    INSTAGRAM_URL = f"https://instagram.com/{INSTAGRAM_HANDLE.lstrip('@')}"
    WHATSAPP_ADMIN = os.getenv("WHATSAPP_ADMIN", "6289674104388")
    SUPPLIER_DEFAULT = os.getenv("SUPPLIER_DEFAULT", "GMT Alauddin")

    SECRET_KEY = os.getenv("SECRET_KEY", "tfix-phone-dev-secret")
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "tfixadmin")

    DATABASE_URL = (os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DB_URL") or "").strip()
    DATABASE_PATH = _resolve_db_path()

    SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    SUPABASE_SERVICE_ROLE_KEY = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    SUPABASE_STORAGE_BUCKET = (os.getenv("SUPABASE_STORAGE_BUCKET") or "tfix-uploads").strip()

    UPLOAD_FOLDER = "/tmp/tfix_uploads" if IS_VERCEL else os.path.join(BASE_DIR, "static", "uploads")
    MAX_CONTENT_LENGTH = (4 if IS_VERCEL else 6) * 1024 * 1024  # 4 MB di Vercel Hobby, 6 MB lokal
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "svg"}

    RESERVE_ALLOCATION_DEFAULT = float(
        os.getenv("RESERVE_ALLOCATION_DEFAULT", "10")
    )
    APP_MODE = os.getenv("APP_MODE", "all").strip().lower()
