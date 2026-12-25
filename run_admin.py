import os
from app import create_app

app = create_app(mode="admin")

if __name__ == "__main__":
    port = int(os.getenv("ADMIN_PORT", "5001"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
