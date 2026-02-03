# test_read_last_state.py
from db_aw2 import _connect

with _connect() as con:
    rows = con.execute("""
        SELECT created_at, symbol, evento, msg
        FROM aw3_log_aw
        WHERE evento='STATE'
        ORDER BY id DESC
        LIMIT 40
    """).fetchall()

for r in reversed(rows):
    print(r)
