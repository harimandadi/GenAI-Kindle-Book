"""Shared persistence: a connection pool and a checkpointer."""
import os
import sys
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from ch19_04_encryption import serializer

def open_pool(url, size=10):
    pool = ConnectionPool(
        url, min_size=1, max_size=size, open=False,
        timeout=10,                  # wait, then fail loudly
        check=ConnectionPool.check_connection,
        kwargs={"autocommit": True, "row_factory": dict_row,
                "prepare_threshold": 0})
    pool.open(wait=True)
    return pool

def checkpointer(pool):
    return PostgresSaver(pool, serde=serializer())

if __name__ == "__main__":
    # A release step, run once: never at every replica's start
    from ch18_03_records_pg import create_tables
    if sys.argv[1:] != ["migrate"]:
        sys.exit("usage: python ch18_01_postgres.py migrate")
    with open_pool(os.environ["DATABASE_URL"], 2) as pool:
        checkpointer(pool).setup()
        create_tables(pool)
    print("database is ready")
