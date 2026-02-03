# test_read_last_pos.py
import json
from db_aw2 import _connect

with _connect() as con:
    rows = con.execute("""
        SELECT created_at, symbol, payload_json
        FROM aw4_pos_ex
        ORDER BY id DESC
        LIMIT 12
    """).fetchall()

for created_at, symbol, payload_json in reversed(rows):
    p = json.loads(payload_json)
    pos = p.get("pos", {}) or {}
    print(
        created_at,
        symbol,
        "last=", p.get("last"),
        "has_pos=", pos.get("has_pos"),
        "side=", pos.get("side"),
        "contracts=", pos.get("contracts"),
        "err=", pos.get("error")
    )
