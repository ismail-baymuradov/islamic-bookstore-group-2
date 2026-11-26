import os
import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(
        host=os.environ['DB_HOST'], port=os.environ.get('DB_PORT', '5432'),
        dbname=os.environ['DB_NAME'], user=os.environ['DB_USER'],
        password=os.environ['DB_PASSWORD'], row_factory=dict_row,
        connect_timeout=5,
    )
