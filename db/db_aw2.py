# db/db_aw2.py
import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DB_FP = os.getenv("DB_PATH")
if not DB_FP:
    raise RuntimeError("DB_PATH não definido no .env")

DB_SCHEMA_VERSION = 2


def _connect() -> sqlite3.Connection:
    """Conecta no SQLite do AW2 e garante schema básico."""
    os.makedirs(os.path.dirname(DB_FP), exist_ok=True)
    con = sqlite3.connect(DB_FP)
    con.execute("PRAGMA journal_mode=WAL;")  # opcional, mas bom p/ concorrência
    _ensure_schema(con)
    return con


def _ensure_schema(con: sqlite3.Connection) -> None:
    """Inicializa schema só quando necessário (controlado por meta.schema_version)."""
    cur = con.cursor()

    # Tabela meta sempre existe
    cur.execute("""
    CREATE TABLE IF NOT EXISTS meta (
        k TEXT PRIMARY KEY,
        v TEXT NOT NULL
    )
    """)

    row = cur.execute("SELECT v FROM meta WHERE k='schema_version'").fetchone()
    current = int(row[0]) if row else 0

    if current >= DB_SCHEMA_VERSION:
        return  # ✅ já pronto, não repete nada

    # ===== MIGRAÇÃO v1 =====
    if current < 1:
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
        cur.execute("CREATE INDEX IF NOT EXISTS idx_aw3_log_symbol ON aw3_log_aw(symbol)")

        cur.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('schema_version','1')")

    con.commit()

    # ===== MIGRAÇÃO v2 =====
    if current < 2:
        # Campeões do WO
        cur.execute("""
        CREATE TABLE IF NOT EXISTS aw1_campeoes_wo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            dir_wo TEXT NOT NULL
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_aw1_wo_symbol ON aw1_campeoes_wo(symbol)")

        # Info do RDE (chancela + payload)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS aw2_info_rde (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            rde_ok INTEGER NOT NULL,
            payload_json TEXT NOT NULL
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_aw2_rde_symbol ON aw2_info_rde(symbol)")

        # Snapshot de posição (payload)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS aw4_pos_ex (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_aw4_pos_symbol ON aw4_pos_ex(symbol)")

        cur.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('schema_version','2')")


def db_log(symbol: str, origem: str, evento: str, msg: str) -> None:
    """Registra evento no log do AW2."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as con:
        con.execute(
            "INSERT INTO aw3_log_aw(created_at, symbol, origem, evento, msg) VALUES(?,?,?,?,?)",
            (now, symbol, origem, evento, msg)
        )
        con.commit()

import json

def _last_payload(con, table: str, symbol: str):
    cur = con.cursor()
    row = cur.execute(
        f"SELECT payload_json FROM {table} WHERE symbol=? ORDER BY id DESC LIMIT 1",
        (symbol,)
    ).fetchone()
    return row[0] if row else None


def db_put_campeao_wo(symbol: str, dir_wo: str) -> bool:
    """
    Insere campeão WO. Retorna True se inseriu (mudou), False se ignorou (igual ao último).
    """
    symbol = (symbol or "").strip().upper()
    dir_wo = (dir_wo or "").strip().upper()

    if not symbol:
        raise ValueError("symbol vazio em db_put_campeao_wo")
    if dir_wo not in ("LONG", "SHORT"):
        raise ValueError(f"dir_wo inválido: {dir_wo!r} (esperado LONG/SHORT)")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as con:
        cur = con.cursor()
        last = cur.execute(
            "SELECT dir_wo FROM aw1_campeoes_wo WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
        if last and last[0] == dir_wo:
            return False

        cur.execute(
            "INSERT INTO aw1_campeoes_wo(created_at, symbol, dir_wo) VALUES(?,?,?)",
            (now, symbol, dir_wo)
        )
        con.commit()
        return True


def db_put_rde(symbol: str, rde_ok: bool, payload: dict) -> bool:
    """
    Insere snapshot do RDE (ok + payload) somente se mudou payload ou rde_ok.
    payload é dict (será json).
    Retorna True se inseriu, False se ignorou.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise ValueError("symbol vazio em db_put_rde")
    if payload is None:
        payload = {}

    payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    rde_ok_i = 1 if bool(rde_ok) else 0

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as con:
        cur = con.cursor()
        row = cur.execute(
            "SELECT rde_ok, payload_json FROM aw2_info_rde WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()

        if row and int(row[0]) == rde_ok_i and (row[1] or "") == payload_json:
            return False

        cur.execute(
            "INSERT INTO aw2_info_rde(created_at, symbol, rde_ok, payload_json) VALUES(?,?,?,?)",
            (now, symbol, rde_ok_i, payload_json)
        )
        con.commit()
        return True


# def db_put_pos(symbol: str, payload: dict) -> bool:
#     """
#     Insere snapshot de posição (payload) somente se mudou.
#     Retorna True se inseriu, False se ignorou.
#     """
#     symbol = (symbol or "").strip().upper()
#     if not symbol:
#         raise ValueError("symbol vazio em db_put_pos")
#     if payload is None:
#         payload = {}

#     payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
#     now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

#     with _connect() as con:
#         last = _last_payload(con, "aw4_pos_ex", symbol)
#         if last is not None and last == payload_json:
#             return False

#         con.execute(
#             "INSERT INTO aw4_pos_ex(created_at, symbol, payload_json) VALUES(?,?,?)",
#             (now, symbol, payload_json)
#         )
#         con.commit()
#         return True

# def db_put_pos(symbol: str, payload: dict) -> bool:
#     """
#     Insere snapshot de posição (payload) somente se mudou.
#     Regra: ignora telemetria volátil (ex: 'last') no critério de mudança.
#     Retorna True se inseriu, False se ignorou.
#     """
#     symbol = (symbol or "").strip().upper()
#     if not symbol:
#         raise ValueError("symbol vazio em db_put_pos")
#     if payload is None:
#         payload = {}

#     # ✅ normaliza para comparar: remove campos voláteis
#     payload_cmp = dict(payload)  # shallow copy
#     payload_cmp.pop("last", None)   # ignora preço (muda toda hora)

#     # Se você quiser ignorar também timestamp interno, tick, etc:
#     payload_cmp.pop("tick", None)

#     payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
#     payload_cmp_json = json.dumps(payload_cmp, ensure_ascii=False, sort_keys=True)
#     now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

#     with _connect() as con:
#         last_payload_json = _last_payload(con, "aw4_pos_ex", symbol)
#         if last_payload_json is not None:
#             # ✅ compara usando a versão normalizada do último registro
#             try:
#                 last_payload = json.loads(last_payload_json)
#             except Exception:
#                 last_payload = {}

#             last_cmp = dict(last_payload or {})
#             last_cmp.pop("last", None)
#             last_cmp.pop("tick", None)

#             last_cmp_json = json.dumps(last_cmp, ensure_ascii=False, sort_keys=True)

#             if last_cmp_json == payload_cmp_json:
#                 return False

#         con.execute(
#             "INSERT INTO aw4_pos_ex(created_at, symbol, payload_json) VALUES(?,?,?)",
#             (now, symbol, payload_json)
#         )
#         con.commit()
#         return True

def db_put_pos(symbol: str, payload: dict) -> bool:
    """
    Insere snapshot de posição (payload) somente se mudou.
    Critério de mudança: somente campos estruturais da posição.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise ValueError("symbol vazio em db_put_pos")
    if payload is None:
        payload = {}

    pos = payload.get("pos") or {}

    # ✅ assinatura estrutural: muda só quando a posição "mudou de verdade"
    sig = {
        "has_pos": bool(pos.get("has_pos")),
        "side": (pos.get("side") or "").lower() if pos.get("side") else None,
        "contracts": float(pos.get("contracts") or 0.0),
        # se quiser, pode incluir:
        # "entry": float(pos.get("entry") or 0.0),
        # "leverage": int(pos.get("leverage") or 0),
    }

    payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    sig_json = json.dumps(sig, ensure_ascii=False, sort_keys=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _connect() as con:
        last_payload_json = _last_payload(con, "aw4_pos_ex", symbol)
        if last_payload_json is not None:
            try:
                last_payload = json.loads(last_payload_json) or {}
            except Exception:
                last_payload = {}

            last_pos = last_payload.get("pos") or {}
            last_sig = {
                "has_pos": bool(last_pos.get("has_pos")),
                "side": (last_pos.get("side") or "").lower() if last_pos.get("side") else None,
                "contracts": float(last_pos.get("contracts") or 0.0),
                # manter igual ao sig acima
            }
            last_sig_json = json.dumps(last_sig, ensure_ascii=False, sort_keys=True)

            if last_sig_json == sig_json:
                return False

        con.execute(
            "INSERT INTO aw4_pos_ex(created_at, symbol, payload_json) VALUES(?,?,?)",
            (now, symbol, payload_json)
        )
        con.commit()
        return True


def db_get_ult_campeoes(limit: int = 5):
    """
    Retorna os últimos campeões WO (até 'limit'), como lista [(symbol, dir_wo, created_at), ...]
    """
    limit = int(limit)
    if limit <= 0:
        limit = 5
    if limit > 20:
        limit = 20

    with _connect() as con:
        rows = con.execute(
            "SELECT symbol, dir_wo, created_at FROM aw1_campeoes_wo ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return rows


def db_get_rde_ok(symbol: str) -> bool:
    """
    Retorna o último rde_ok para o symbol (False se não houver registro).
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return False
    with _connect() as con:
        row = con.execute(
            "SELECT rde_ok FROM aw2_info_rde WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
    return bool(row[0]) if row else False

# ======= passo 9.1

def db_get_dir_wo(symbol: str):
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None
    with _connect() as con:
        row = con.execute(
            "SELECT dir_wo FROM aw1_campeoes_wo WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
    return row[0] if row else None


def db_get_rde(symbol: str):
    """
    Retorna (rde_ok: bool, payload: dict) ou (None, None) se não houver.
    """
    import json
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None, None
    with _connect() as con:
        row = con.execute(
            "SELECT rde_ok, payload_json FROM aw2_info_rde WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
    if not row:
        return None, None
    rde_ok = bool(int(row[0]))
    payload = json.loads(row[1]) if row[1] else {}
    return rde_ok, payload

#  =================   PASSO 9.1.A   ========================

def db_get_dir_wo(symbol: str):
    """
    Retorna "LONG"/"SHORT" ou None
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None
    with _connect() as con:
        row = con.execute(
            "SELECT dir_wo FROM aw1_campeoes_wo WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
    return row[0] if row else None


def db_get_rde(symbol: str):
    """
    Retorna (rde_ok: bool, payload: dict) ou (None, None) se não houver registro.
    """
    import json
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None, None
    with _connect() as con:
        row = con.execute(
            "SELECT rde_ok, payload_json FROM aw2_info_rde WHERE symbol=? ORDER BY id DESC LIMIT 1",
            (symbol,)
        ).fetchone()
    if not row:
        return None, None
    rde_ok = bool(int(row[0]))
    payload = json.loads(row[1]) if row[1] else {}
    return rde_ok, payload
