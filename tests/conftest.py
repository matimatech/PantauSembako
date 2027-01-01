import pytest


def _db_available() -> bool:
    try:
        from pantausembako.storage.db import get_database_url
        import psycopg

        with psycopg.connect(get_database_url()) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False


skip_no_db = pytest.mark.skipif(
    not _db_available(), reason="Database not available"
)
