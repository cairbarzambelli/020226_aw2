import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
db_path = os.getenv("DB_PATH")

print("DB_PATH =", db_path)
if not db_path:
    raise SystemExit("ERRO: DB_PATH não carregou do .env")

con = sqlite3.connect(db_path)
cur = con.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS aw3_log_aw (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    symbol TEXT,
    origem TEXT NOT NULL,
    evento TEXT NOT NULL,
    msg TEXT NOT NULL
)
""")

# índice simples (opcional mas bom)
cur.execute("CREATE INDEX IF NOT EXISTS idx_aw3_log_symbol ON aw3_log_aw(symbol)")

# teste: inserir 1 linha de log
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
cur.execute(
    "INSERT INTO aw3_log_aw(created_at, symbol, origem, evento, msg) VALUES(?,?,?,?,?)",
    (now, "TEST", "SCHEMA", "INIT", "aw3_log_aw criada com sucesso")
)

con.commit()

# confere contagem
n = cur.execute("SELECT COUNT(*) FROM aw3_log_aw").fetchone()[0]
print("rows_aw3_log_aw =", n)

con.close()
print("OK: aw3_log_aw criada e log de teste inserido.")
