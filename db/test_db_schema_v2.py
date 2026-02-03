from db_aw2 import _connect

with _connect() as con:
    cur = con.cursor()
    tables = cur.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table'
        ORDER BY name
    """).fetchall()

print("Tabelas:")
for (t,) in tables:
    print(" -", t)
