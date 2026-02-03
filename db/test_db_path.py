
import os
import sqlite3
from dotenv import load_dotenv

load_dotenv()  # lê o .env do diretório atual (se rodar a partir do RAIZ)

db_path = os.getenv("DB_PATH")
raiz = os.getenv("RAIZ")

print("RAIZ =", raiz)
print("DB_PATH =", db_path)

if not db_path:
    raise SystemExit("ERRO: DB_PATH não carregou do .env")

# cria pastas e o db (sqlite cria o arquivo ao conectar)
os.makedirs(os.path.dirname(db_path), exist_ok=True)

con = sqlite3.connect(db_path)
con.execute("SELECT 1;")
con.close()

print("OK: DB criado/conectado em:", db_path)
