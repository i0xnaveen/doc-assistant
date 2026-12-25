from app.config import settings
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from pgvector.psycopg import register_vector

_pool: ConnectionPool | None = None

def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(conninfo = settings.database_url, kwargs = {"row_factory": dict_row}, configure = register_vector, open = True)
    return _pool




def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
