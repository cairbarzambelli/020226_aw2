# wo_aw2_min_v01.py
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
HEARTBEAT_CICLOS = int(os.getenv("HEARTBEAT_CICLOS", "15") or "15")  # WO pode ser mais lento
MAX_ATIVOS = int(os.getenv("MAX_ATIVOS", "5") or "5")
DEBUG = int(os.getenv("DEBUG", "1") or "1")

TF = os.getenv("WO_TF", "15m")               # default: 15m
EMA_N = int(os.getenv("WO_EMA_N", "50") or "50")  # default: EMA50
OHLCV_LIMIT = int(os.getenv("WO_OHLCV_LIMIT", "120") or "120")

from db.db_aw2 import db_log, db_put_campeao_wo
from core.exchange_ro_v01 import build_exchange_readonly


def listar_jobs(job_dir: str):
    files = []
    for fn in os.listdir(job_dir):
        if fn.lower().endswith(".json"):
            files.append(os.path.join(job_dir, fn))
    files.sort()
    return files[:max(1, min(MAX_ATIVOS, 5))]


def ler_symbol_do_job(job_fp: str) -> str:
    with open(job_fp, "r", encoding="utf-8") as f:
        j = json.load(f)
    sym = j.get("symbol") or j.get("ativo") or j.get("pair") or ""
    return str(sym).strip().upper()


def ema(values, n: int):
    """
    EMA clássica (alpha=2/(n+1)).
    Retorna último valor EMA.
    """
    if not values or n <= 1:
        return None
    alpha = 2.0 / (n + 1.0)
    e = values[0]
    for v in values[1:]:
        e = alpha * v + (1 - alpha) * e
    return e


def wo_dir_by_ema(ex, symbol: str, tf: str, ema_n: int, limit: int):
    """
    Direção:
      close > EMA -> LONG
      close < EMA -> SHORT
    """
    ohlcv = ex.fetch_ohlcv(symbol, timeframe=tf, limit=limit)
    if not ohlcv or len(ohlcv) < ema_n + 5:
        return None, None, None  # dir, last_close, last_ema

    closes = [float(c[4]) for c in ohlcv]  # close
    last_close = closes[-1]
    last_ema = ema(closes, ema_n)
    if last_ema is None:
        return None, last_close, None

    if last_close > last_ema:
        return "LONG", last_close, last_ema
    else:
        return "SHORT", last_close, last_ema


def main_loop():
    db_log("AW2", "WO", "BOOT", f"WO_MIN v01 | tf={TF} | ema={EMA_N} | jobs={JOBS_DIR} | max_ativos={MAX_ATIVOS}")
    ex = build_exchange_readonly()
    db_log("AW2", "WO", "READY", "exchange readonly pronto (ohlcv)")

    jobs = listar_jobs(JOBS_DIR)
    if not jobs:
        db_log("AW2", "WO", "ERRO", "Nenhum job .json em jobs/")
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
            db_log("AW2", "WO", "HEARTBEAT", f"tick={tick} | {stamp} | ativos={len(symbols)}")
            if DEBUG:
                print(f"[WO] tick={tick} | {stamp} | ativos={len(symbols)}")

            for sym in symbols:
                try:
                    direcao, last_close, last_ema = wo_dir_by_ema(ex, sym, TF, EMA_N, OHLCV_LIMIT)
                    if direcao is None:
                        db_log(sym, "WO", "SKIP", f"sem dados suficientes p/ EMA (tf={TF}, ema={EMA_N})")
                        if DEBUG:
                            print(f"  {sym}: SKIP (dados insuficientes)")
                        continue

                    changed = db_put_campeao_wo(sym, direcao)
                    msg = f"dir_wo={direcao} | close={last_close} | ema{EMA_N}={last_ema} | changed={changed}"
                    db_log(sym, "WO", "PUBLISH", msg)

                    if DEBUG:
                        print(f"  {sym}: {msg}")

                except Exception as e:
                    db_log(sym, "WO", "ERRO", f"falha wo_dir_by_ema: {e!r}")
                    if DEBUG:
                        print(f"  {sym}: ERRO {e!r}")

            time.sleep(max(5, HEARTBEAT_CICLOS))

    except KeyboardInterrupt:
        db_log("AW2", "WO", "STOP", "Parado por Ctrl+C (KeyboardInterrupt)")
        print("[WO] STOP por Ctrl+C")


if __name__ == "__main__":
    main_loop()
