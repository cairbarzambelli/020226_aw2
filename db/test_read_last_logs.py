from db_aw2 import _connect

with _connect() as con:
    rows = con.execute("""
        SELECT id, created_at, symbol, origem, evento, msg
        FROM aw3_log_aw
        ORDER BY id DESC
        LIMIT 60
    """).fetchall()

for r in reversed(rows):
    print(r)
