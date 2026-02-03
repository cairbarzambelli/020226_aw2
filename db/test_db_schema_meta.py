import os
import sqlite3
from dotenv import load_dotenv

load_dotenv()
db_path = os.getenv("DB_PATH")

print("DB_PATH =", db_path)
if not db_path:
    raise SystemExit("ERRO: DB_PATH não carregou do .env")

con = sqlite3.connect(db_path)
cur = con.cursor()

# cria tabela meta
cur.execute("""
CREATE TABLE IF NOT EXISTS meta (
    k TEXT PRIMARY KEY,
    v TEXT NOT NULL
)
""")

# grava schema_version = 1
cur.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('schema_version','1')")

con.commit()

# confere
row = cur.execute("SELECT v FROM meta WHERE k='schema_version'").fetchone()
print("schema_version =", row[0] if row else None)

con.close()
print("OK: meta criada e schema_version gravada.")
