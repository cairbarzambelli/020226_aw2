#-*- coding: utf-8 -*-
# ============================================================
# ⚙️ TOOLS AVANTI
# Utilitários principais — logging, colorização, arquivos JSON.
# ============================================================

import os
from datetime import datetime


from paleta_v12 import HIGHLIGHTS

def _colorize_console(msg:str)->str:
    try:
        out = msg
        for pat, repl in HIGHLIGHTS:
            out = pat.sub(repl, out)
        return out
    except Exception:
        return msg
# Alias público
colorize = _colorize_console

def _banner():
    try:
        print("\n" * 1)  # espaçamento inicial
        print("╔" + "═" * 54 + "╗")
        print("║ 🚁                   AVANT WAY                       ║")
        print("║ ☀️      BESTDEAL    -   DRE   -    MONITOR           ║")
        print("║ ☀️   AVALIAÇÃO PARA ENTRAR EM UM MOMENTO PRÓSPERO    ║")
        print("╚" + "═" * 54 + "╝")
        print("\n" * 1)  # espaçamento final
    except Exception as e:
        print(f"[WARN] Falha ao exibir banner: {e}")
banner = _banner
# -------------------------------------------------------------
# Utilitários de log
# -------------------------------------------------------------
def log_console(msg: str, log_fp=None):
    from datetime import datetime

    stamp = datetime.now().strftime("[%Y%m%d %H%M%S]")
    line_plain = f"{stamp} {msg}"

    # console (colorido)
    try:
        print(_colorize_console(line_plain))
    except Exception:
        print(line_plain)

    # arquivo (sempre limpo)
    if log_fp:
        log_fp.write(line_plain + "\n")  # ✅ repõe o \n
        log_fp.flush()

def agora_stamp():
    """Retorna timestamp detalhado para logs e checkpoints."""
    return datetime.now().strftime("%Y%m%d %H%M%S.%f")[:-3]  # milissegundos (3 dígitos)

def log_path_for(symbol_print: str) -> str:
    os.makedirs("logs", exist_ok=True)
    # arquivo único por ativo (continuo por dia)
    fname = f"monitor_{symbol_print}.log"
    return os.path.join("logs", fname)



def normalize_symbol_for_usdm(raw: str) -> str:
    # aceitamos "ADAUSDT" ou "ADA/USDT:USDT" — converte para o formato ccxt-perp
    s = raw.strip().upper()
    if ":" in s or "/" in s:
        return s
    # ccxt para USDM perp aceita "ADA/USDT:USDT"
    base = s.replace("USDT", "")
    return f"{base}/USDT:USDT"


def normalize_symbol(sym: str) -> str:
    # exemplos: "COOKIE/USDT:USDT" -> "COOKIEUSDT"; "btc/usdt" -> "BTCUSDT"
    s = sym.upper().replace("USDT:USDT", "USDT")
    for ch in ("/", ":", "-", "_", " "):
        s = s.replace(ch, "")
    return s


def compact_symbol_for_print(norm: str) -> str:
    # "ADA/USDT:USDT" -> "BTCUSDT"
    return norm.split(":")[0].replace("/", "")
