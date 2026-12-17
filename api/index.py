"""Vercel serverless entrypoint for the PantauSembako FastAPI dashboard."""

from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pantausembako.web.app import app  # noqa: E402, F401
