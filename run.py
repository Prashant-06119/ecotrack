"""Application entry point for local development and Gunicorn."""

import os
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

env_name = os.getenv("FLASK_ENV", "development")
app = create_app(env_name)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=app.config.get("DEBUG", False))
