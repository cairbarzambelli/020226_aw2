# executor_aw2_readonly_v03.py
import os
import sys
import json
import time
from datetime import datetime
from dotenv import load_dotenv

# ✅ garante que o RAIZ do projeto (.. do core) está no sys.path
RAIZ_FS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if RAIZ_FS not in sys.path:
    sys.path.insert(0, RAIZ_FS)

load_dotenv()

RAIZ = os.getenv("RAIZ", r"C:\python-projetos\020226_aw2")
JOBS_DIR = os.getenv("JOBS_DIR", os.path.join(RAIZ, "jobs"))
HEARTBEAT_CICLOS = int(os.getenv("HEARTBEAT_CICLOS", "5") or "5")



from db.db_aw2 import (
    db_log,
    db_put_campeao_wo,
    db_put_rde,
    db_put_pos
)


from core.exchange_ro_v01 import build_exchange_readonly, safe_fetch_last_price, fetch_position_snapshot
ex = build_exchange_readonly()
db_log("AW2", "EXCHANGE", "READY", "exchange readonly pronto (ticker+positions)")


from db.db_aw2 import db_get_dir_wo, db_get_rde


MAX_ATIVOS = 5


def listar_jobs(job_dir: str):
    files = []
    for fn in os.listdir(job_dir):
        if fn.lower().endswith(".json"):
            files.append(os.path.join(job_dir, fn))
    files.sort()
    return files[:MAX_ATIVOS]


def ler_symbol_do_job(job_fp: str) -> str:
    with open(job_fp, "r", encoding="utf-8") as f:
        j = json.load(f)
    # tenta chaves comuns
    sym = j.get("symbol") or j.get("ativo") or j.get("pair") or ""
    return str(sym).strip().upper()


def main_loop():
    db_log("AW2", "EXECUTOR", "BOOT", f"READONLY v01 | JOBS_DIR={JOBS_DIR} | MAX_ATIVOS={MAX_ATIVOS}")

    jobs = listar_jobs(JOBS_DIR)
    if not jobs:
        db_log("AW2", "EXECUTOR", "ERRO", "Nenhum job .json encontrado em jobs/")
        print("ERRO: sem jobs")
        return
    # símbolos
    symbols = []
    for fp in jobs:
        s = ler_symbol_do_job(fp)
        if s:
            symbols.append(s)
        else:
            symbols.append("SEM_SYMBOL")

    # estado de alternância (pra simular variações)
    tick = 0


    # while True:
    #     tick += 1
    #     agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    #     print("444444444444444444")
    #     db_log("AW2", "EXECUTOR", "HEARTBEAT", f"tick={tick} | {agora} | ativos={len(symbols)}")
    #     print("55555555555555")
    #     for i, sym in enumerate(symbols):
    #         print("66666666666")
    #         # alterna só para provar “mudou”
    #         dir_wo = "LONG" if (tick + i) % 2 == 0 else "SHORT"
    #         rde_ok = ((tick + i) % 3 != 0)

    #         # payloads fictícios
    #         payload_rde = {
    #             "tick": tick,
    #             "dir_wo": dir_wo,
    #             "score": round(50 + (i * 7.3) + (tick % 10), 1),
    #             "observ": "readonly_sim"
    #         }
    #         print("77777777777777")
    #         payload_pos = {
    #             "tick": tick,
    #             "pos": "none" if rde_ok else "open",
    #             "qty": 0.0 if rde_ok else 0.01
    #         }
    #         print("9999999999999999999")

    #         changed_wo = db_put_campeao_wo(sym, dir_wo)
    #         changed_rde = db_put_rde(sym, rde_ok, payload_rde)
    #         changed_pos = db_put_pos(sym, payload_pos)
    #         print("aaaaaaaaaaaaaaaaaa")
    #         # log leve (só quando houve mudança)
    #         if changed_wo or changed_rde or changed_pos:
    #             db_log(sym, "EXECUTOR", "UPDATE",
    #                    f"WO={dir_wo}({changed_wo}) | RDE_OK={rde_ok}({changed_rde}) | POS({changed_pos})")
    #         print("bbbbbbbbbbbbbbbbbbbbbbbb")
    #     # controla frequência pelo HEARTBEAT_CICLOS (simples)
    #     time.sleep(max(1, HEARTBEAT_CICLOS))
    try:
        while True:
            tick += 1
            agora = datetime.now().strftime("%Y%m%d-%H%M%S")
            print(f"[AW2] tick={tick} | {agora} | ativos={len(symbols)}")  # 1 linha limpa
            db_log("AW2", "EXECUTOR", "HEARTBEAT", f"tick={tick} | {agora} | ativos={len(symbols)}")

            for i, sym in enumerate(symbols):

                # dir_wo = "LONG" if (tick + i) % 2 == 0 else "SHORT"
                # rde_ok = ((tick + i) % 3 != 0)

                dir_wo = db_get_dir_wo(sym)          # "LONG"/"SHORT"/None

                rde_ok, payload_rde = db_get_rde(sym)  # True/False/None, dict/None
                payload_rde = {"tick": tick, "dir_wo": dir_wo, "score": round(50 + (i * 7.3) + (tick % 10), 1)}


                last = safe_fetch_last_price(ex, sym)
                pos  = fetch_position_snapshot(ex, sym)

                has_pos = bool(pos.get("has_pos"))
                if has_pos:
                    estado = "em_atendimento"
                elif dir_wo in ("LONG", "SHORT") and rde_ok is True:
                    estado = "operador"
                else:
                    estado = "standby"

                db_log(sym, "EXECUTOR", "STATE",
                        f"estado={estado} | dir_wo={dir_wo} | rde_ok={rde_ok} | last={last} | has_pos={has_pos}")


                # payload_pos = {"tick": tick, "pos": "none" if rde_ok else "open", "qty": 0.0 if rde_ok else 0.01}
                # payload_pos = {"tick": tick, "last": last, "pos": pos}
                payload_pos = {"last": last, "pos": pos}


                changed_wo = db_put_campeao_wo(sym, dir_wo)
                changed_rde = db_put_rde(sym, rde_ok, payload_rde)
                # changed_pos = db_put_pos(sym, payload_pos)
                changed_pos = db_put_pos(sym, payload_pos)




                # if changed_wo or changed_rde or changed_pos:
                #     db_log(sym, "EXECUTOR", "UPDATE",
                #         f"WO={dir_wo}({changed_wo}) | RDE_OK={rde_ok}({changed_rde}) | POS({changed_pos})")
                if changed_wo or changed_rde or changed_pos:
                    db_log(sym, "EXECUTOR", "UPDATE",
                        f"WO={dir_wo}({changed_wo}) | RDE_OK={rde_ok}({changed_rde}) | last={last} | POS({changed_pos})")

                time.sleep(max(1, HEARTBEAT_CICLOS))

    except KeyboardInterrupt:
        db_log("AW2", "EXECUTOR", "STOP", "Parado por Ctrl+C (KeyboardInterrupt)")
        print("[AW2] STOP por Ctrl+C")


if __name__ == "__main__":
    main_loop()
