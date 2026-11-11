import sys
from pathlib import Path

import pytest

# Pastikan modul di root proyek (app, cf, db) bisa diimpor dari folder tests.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    """Aplikasi uji dengan basis data sementara (tidak menyentuh basis data asli)."""
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "kunci-uji",
        "DATABASE": str(tmp_path / "uji.db"),
    })


@pytest.fixture
def client(app):
    return app.test_client()
