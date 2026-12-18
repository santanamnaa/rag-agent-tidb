"""Explicit sandbox probe. Never load .env or echo connection errors."""
import os
from contextlib import closing

import mysql.connector

from rag_agent.tls import verified_tls


def probe():
    env = os.environ
    if env.get("TIDB_SANDBOX") != "1" or not all(
        env.get(key) for key in ("TIDB_HOST", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DATABASE")
    ):
        return False
    with closing(mysql.connector.connect(
        host=env["TIDB_HOST"], port=int(env.get("TIDB_PORT", "4000")),
        user=env["TIDB_USER"], password=env["TIDB_PASSWORD"],
        database=env["TIDB_DATABASE"], **verified_tls()
    )) as conn, conn.cursor() as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone() == (1,)


if __name__ == "__main__":
    try:
        ok = probe()
    except Exception:
        ok = False
    if not ok:
        raise SystemExit("Sandbox check failed. Check opt-in, network, TLS and login.")
    print("Verified TLS and SELECT 1 succeeded.")
