"""Vercel entry point: all workers use the same explicitly configured database."""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Do not initialize or seed a database in a serverless request worker.
# A missing URL must fail closed rather than silently losing user data.
from app import create_app  # noqa: E402

app = create_app("production", require_shared_database=True)
