import psycopg
from pgvector.psycopg import register_vector

from pipeline import config


def connect(register: bool = True) -> psycopg.Connection:
    """Connection to config.DATABASE_URL. Pass register=False before the vector extension exists (migrate)."""
    conn = psycopg.connect(config.DATABASE_URL)
    if register:
        register_vector(conn)
    return conn
