# executor_aw2_readonly_v05.py
import os
import sys
import json
import time
from datetime import datetime
from dotenv import load_dotenv

# ✅ garante RAIZ no sys.path (para importar db/ e core/)
RAIZ_FS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if RAIZ_FS not in sys.path:
    sys.path.insert(0, RAIZ_FS)

load_dotenv()

RAIZ = os.getenv("RAIZ", RAIZ_FS)
JOBS_DIR = os.getenv("JOBS_DIR", os.path.join(RAIZ, "jobs"))
HEARTBEAT_CICLOS = int(os.getenv("HEARTBEAT_CICLOS", "5") or "5")
MAX_ATIVOS = int(os.getenv("MAX_ATIVOS", "5") or "5")
DEBUG = int(os.getenv("DEBUG", "1") or "1")

from db.db_aw2 import (
    db_log,
    db_put_pos,
    db_get_dir_wo,
    db_get_rde,
)

from core.exchange_ro_v01 import (
    build_exchange_readonly,
    safe_fetch_last_price,
    fetch_position_snapshot,
)


def listar_jobs(job_dir: str):
    files = []
    for fn in os.listdir(job_dir):
        if fn.lower().endswith(".json"):
            files.append(os.path.join(job_dir, fn))
    files.sort()
    # AW2: limite global (máx 5)
    return files[:max(1, min(MAX_ATIVOS, 5))]


def ler_symbol_do_job(job_fp: str) -> str:
    with open(job_fp, "r", encoding="utf-8") as f:
        j = json.load(f)
    sym = j.get("symbol") or j.get("ativo") or j.get("pair") or ""
    return str(sym).strip().upper()


def calc_estado_aw2(has_pos: bool, dir_wo: str | None, rde_ok: bool | None) -> str:
    # Regra de ouro: posição aberta sempre manda
    if has_pos:
        return "em_atendimento"
    # Sem posição: só vira operador se WO definido e RDE chancelou
    if dir_wo in ("LONG", "SHORT") and (rde_ok is True):
        return "operador"
    return "standby"


def main_loop():
    db_log("AW2", "EXECUTOR", "BOOT", f"READONLY v05 | jobs={JOBS_DIR} | max_ativos={MAX_ATIVOS}")
    ex = build_exchange_readonly()
    db_log("AW2", "EXCHANGE", "READY", "exchange readonly pronto (ticker+positions)")

    jobs = listar_jobs(JOBS_DIR)
    if not jobs:
        db_log("AW2", "EXECUTOR", "ERRO", "Nenhum job .json em jobs/")
        print("ERRO: sem jobs")
        return

    symbols = []
    for fp in jobs:
        s = ler_symbol_do_job(fp)
        symbols.append(s if s else "SEM_SYMBOL")

    tick = 0

    try:
        while True:
            tick += 1
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            print(f"[AW2] tick={tick} | {stamp} | ativos={len(symbols)}")
            db_log("AW2", "EXECUTOR", "HEARTBEAT", f"tick={tick} | {stamp} | ativos={len(symbols)}")

            for sym in symbols:
                # --- Barramento (DB): WO e RDE ---
                dir_wo = db_get_dir_wo(sym)            # "LONG"/"SHORT"/None
                rde_ok, payload_rde = db_get_rde(sym)  # True/False/None, dict/None

                # --- Exchange READONLY real ---
                last = None
                pos = {}

                try:
                    last = safe_fetch_last_price(ex, sym)
                except Exception as e:
                    pos = {"symbol": sym, "error_last": str(e), "has_pos": False}

                if not pos:
                    try:
                        pos = fetch_position_snapshot(ex, sym)
                    except Exception as e:
                        pos = {"symbol": sym, "error_pos": str(e), "has_pos": False}

                has_pos = bool(pos.get("has_pos"))

                # --- Estado AW2 ---
                estado = calc_estado_aw2(has_pos, dir_wo, rde_ok)

                # --- Snapshot posição no DB (LIMPO: sem tick pra não floodar) ---
                payload_pos = {"last": last, "pos": pos}
                changed_pos = db_put_pos(sym, payload_pos)

                # --- Log de estado ---
                msg = (
                    f"estado={estado} | dir_wo={dir_wo} | rde_ok={rde_ok} | "
                    f"last={last} | has_pos={has_pos} | pos_saved={changed_pos}"
                )
                db_log(sym, "EXECUTOR", "STATE", msg)

                if DEBUG:
                    print(f"  {sym}: {msg}")

            time.sleep(max(1, HEARTBEAT_CICLOS))

    except KeyboardInterrupt:
        db_log("AW2", "EXECUTOR", "STOP", "Parado por Ctrl+C (KeyboardInterrupt)")
        print("[AW2] STOP por Ctrl+C")


if __name__ == "__main__":
    main_loop()
