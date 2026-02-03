# monitor_v565.py
from __future__ import annotations
import sys
import time
import keyboard
from datetime import datetime
from typing import Tuple, Optional
from dotenv import load_dotenv
from ccxt import binanceusdm
import json
import pandas as pd
import numpy as np
import os, sys
import random
import re
from typing import Any, Dict, List, Optional, Tuple



from dotenv import load_dotenv
load_dotenv()
RAIZ = os.getenv("RAIZ") or os.getcwd()

from paleta_v12 import HIGHLIGHTS

from tools_v12 import (_banner,
        agora_stamp, log_path_for,
        normalize_symbol_for_usdm,
        compact_symbol_for_print, log_console)


from rde_v257 import rde_v250, RDE_VERSION


from exchange_v30 import (
    read_last_price, read_position,
    BinanceUSDM   )





# Defaults (BASE)
DEF_MARGEM    = 20.0
DEF_ALAV      = 15.0
DEF_ROY_LUCRO = 8.0
DEF_PVL       = 25.0
DEF_RESGATE   = 0.25
DEF_MODO      = "REAL"     # ["REAL", "REAPLICAR"] por hora


# INICIALIZAÇÕES GERAIS
# ------------------------------------------
coletar: bool  = False
coletar_force: bool   = False
posicao_aberta: bool  = False
i: bool               = False

abriu_impressao: bool = False
familia_real: bool    = False
boost: bool           = False

log_fp         = None

mensag_modo     = " "
mensag_alav     = " "
msg_direcao     = ""
msg_direcao1    = ""

lp_VA           = 0.0
mva             = 0.0
vl              = 0.0
bankroll        = 0.0
realized_total  = 0.0
w_alav          = 1.0
w_margem        = 0.0
w_notional      = 0.0           # (J_MARGEM * J_ALAV)
qtde_vezes      = 0
qtde_erro_v8    = 0             # V8 é o nome de uma importante subrotina

qtde_ordem_aguardar  = 0
qtde_ordem_nao_exec  = 0
qtde_monitoria       = 0
qtde_monitoria_exec  = 0
symbol: str = ""
j_direcao: str = ""
j_margem: float = 0.0
J_alav: int = 1
j_ciclo: int = 0
j_roy_lucro: float = 0.0
j_pvl: float = 0.0
j_resgate: float = 0.0
J_modo: str = ""
distancia: float = 0.0
cont: int = 100
mensag_alav: str = ""
qtde_limite: float = 0.0
r = []
d = []
atv: str = ""           # alias de norm_symbol
tipo: str = ""
preco_limite: float = 0.0
motivo: str = ""
p_side_now: str = ""
p_amt: float = 0.0
p_entry: float = 0.0
p_mark: float = 0.0
p_upnl: float = 0.0
p_notional: float = 0.0
p_alav: float = 0.0
p_margem: float = 0.0
p_imr: float = 0.0


r_direcao: str = ""
r_forca: str   = ""
r_motivo: str   = ""
r_absdif: float = 0.0
r_rei: str   = ""
r_rainha: str   = ""
r_principe: str   = ""
r_regente: str   = ""
r_escudeiro: str   = ""


qtde_erro: int = 0
w_roy: float = 0.0
salva_pvl: float = 0.0

side_to_close: str = ""
qty_to_close: float = 0.0
qty: float = 0.0
last_dir_change_ts: float = 0.0
dir_confirm_count: float = 0.0


ENV_DIR = "ambientes"
ENV_ATUAL  = None
FLAG_ATUAL = None
red_l1: str = " "
red_l2: str = " "
red_l3: str = " "
red_l4: str = " "

t_dir_qualify: str = " "
t_dir_qualify_anterior: str = " "
linha01_anterior: str = " "
linha02_anterior: str = " "




PRECISAO = {
    "BTC/USDT:USDT": {
        "mva": 2,
        "va": 2,
        "vl": 2,
        "upnl": 7,
    },

    "COOKIE/USDT:USDT": {
        "mva": 5,
        "va": 5,
        "vl": 5,
        "upnl": 7,
    },
}

# Fallback geral
PRECISAO_DEFAULT = {
    "mva": 6,
    "va": 6,
    "vl": 6,
    "upnl": 7,
}


# last_rde_snapshot = None


def agora_ts():
    return datetime.datetime.now().strftime("%Y%m%d %H%M%S")


def dump_info_estat(info: dict, raiz: str, symbol: str) -> None:
    """Append one JSON line with RDE info for later stats.

    Path: <RAIZ>/info_estat/info_<SYMBOL>_<YYYYMMDD>.jsonl
    """
    try:
        base_dir = os.path.join(raiz, "info_estat")
        os.makedirs(base_dir, exist_ok=True)
        day = datetime.now().strftime("%Y%m%d")
        sym = re.sub(r"[^A-Za-z0-9_]+", "_", symbol)
        fp = os.path.join(base_dir, f"info_{sym}_{day}.jsonl")
        payload = {
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": symbol,
            **(info or {}),
        }
        with open(fp, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except Exception:
        # nunca derrubar o monitor por estatística
        pass



class StopAvanti(Exception):
    """Parada controlada do AVANTI — limpa, sem crash."""
    pass

# foirmata para impressao
def fr_val(valor, atv, tipo):
    # Primeiro tenta achar precisão específica do ativo
    prec = PRECISAO.get(atv, {}).get(tipo)

    # Se não achou, usa fallback geral
    if prec is None:
        prec = PRECISAO_DEFAULT.get(tipo, 4)

    return f"{valor:.{prec}f}"

def _aplica_defaults_args():
    global j_margem, j_alav, j_roy_lucro, j_pvl, j_resgate, modo
    j_margem    = DEF_MARGEM
    j_alav      = DEF_ALAV
    j_roy_lucro = DEF_ROY_LUCRO
    j_pvl       = DEF_PVL
    j_resgate   = DEF_RESGATE
    modo        = DEF_MODO


def _preset_reduz():
    """Conservador: reduz exposição e aumenta folga."""
    global j_margem, j_alav, j_roy_lucro, j_pvl, j_resgate
    j_margem    = round(j_margem * 0.70, 3)
    j_alav      = round(max(1.0, j_alav * 0.70), 3)
    j_roy_lucro = round(max(1.0, j_roy_lucro * 0.90), 3)   # realiza um pouco antes
    j_pvl       = round(j_pvl * 1.15, 3)                   # mais “zona de conforto”
    j_resgate   = round(min(0.90, j_resgate * 1.15), 4)


def _preset_acelera():
    """Airton Senna: aumenta exposição e reduz folga (com micro limpo e alinhado)."""
    global j_margem, j_alav, j_roy_lucro, j_pvl, j_resgate
    j_margem    = round(j_margem * 1.50, 3)
    j_alav      = round(j_alav * 1.20, 3)
    j_roy_lucro = round(j_roy_lucro * 1.15, 3)
    j_pvl       = round(max(1.0, j_pvl * 0.85), 3)
    j_resgate   = round(max(0.01, j_resgate * 0.85), 4)

# ============================================================
#  WRAPPER PARA O AVANTI — cria exchange + segura candles
# ============================================================
def get_exchange_wrapper():
    # from ccxt import binanceusdm

    api_key = os.getenv("BINANCE_API_KEY") or ""
    api_secret = os.getenv("BINANCE_API_SECRET") or ""

    ex_raw = binanceusdm({
        "apiKey": api_key,
        "secret": api_secret,
        "enableRateLimit": True,
        "timeout": 10000,
        "options": {
            "defaultType": "future",
            "adjustForTimeDifference": True,
        },
    })

    try:
        ex_raw.set_sandbox_mode(False)
    except Exception:
        # pass
        safe_shutdown(f"[ERRO] rotina get_exchange_wrapper")
        return

    return BinanceUSDM(ex_raw)


def liberar_env():
    global FLAG_ATUAL

    if FLAG_ATUAL and FLAG_ATUAL.endswith(".lock"):
        flag_free = FLAG_ATUAL.replace(".lock", ".free")
        os.rename(FLAG_ATUAL, flag_free)
        print(f"[ENV] Liberado → {flag_free}")

    FLAG_ATUAL = None


def adquirir_env():
    global ENV_ATUAL, FLAG_ATUAL

    arquivos = os.listdir(ENV_DIR)

    # MUDANÇA Embaralha tudo para balancear o uso
    random.shuffle(arquivos)

    for nome in arquivos:
        if not nome.endswith(".free"):
            continue

        base = nome.replace(".free", "")
        flag_free = os.path.join(ENV_DIR, nome)
        flag_lock = os.path.join(ENV_DIR, base + ".lock")
        caminho_env_real = os.path.join(ENV_DIR, base)

        # Cada arquivo pode ter ATÉ duas tentativas antes de ser considerado erro real
        for tentativa in range(2):
            try:
                #  rename atômico (Windows / Linux / WSL)
                os.rename(flag_free, flag_lock)

                # Sucesso → ambiente reservado
                FLAG_ATUAL = flag_lock
                ENV_ATUAL = caminho_env_real

                load_dotenv(caminho_env_real)

                log_console(f"\n[ENV] Selecionado → {base}",log_fp)
                log_console(f"[ENV] Bandeira → {FLAG_ATUAL}\n", log_fp)

                return base

            except OSError:
                safe_shutdown(f"[ERRO] Falha real ao reservar ).")
                return

    raise RuntimeError("❌ Nenhum ambiente livre (.free) encontrado!")



def safe_shutdown(motivo):
    global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional, qtde_vezes
    global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
    global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
    global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
    global mensag_debug, r, d, tipo, preco_limite, mensag_alav, msg_direcao, msg_direcao1, r_forca, r_log
    global salva_pvl, w_roy
    global qty_to_close, reetrancia, hora_fechar_posicao, coletar_force, mudando_direcao

    global qtde_ordem_aguardar, qtde_ordem_nao_exec
    global qtde_monitoria, qtde_monitoria_exec, qtde_erro_v8
    global log_fp, coletar, coletar_force, r, r_lp, norm_symbol

    log_console("", log_fp)
    log_console("═" * 120, log_fp)

    log_console("                                     ENCERRAMENTO CONTROLADO — Rotina de Segurança", log_fp)
    log_console("═" * 120, log_fp)

    log_console(f"Ativo:{norm_symbol},    Motivo: {motivo}", log_fp)

    try:
        # Registro financeiro básico
        if bankroll is not None and realized_total is not None:
            log_console(f"[CHECKOUT] Bankroll final={bankroll:.6f}", log_fp)
            log_console(f"[CHECKOUT] uPnL={p_upnl:.6f} | Realizado={realized_total:.6f}", log_fp)

        # Totais de ordens
        log_console(
            f"[TOTAIS] aguardar={qtde_ordem_aguardar}, "
            f"nao_exec={qtde_ordem_nao_exec}, "
            f"monitoria={qtde_monitoria},  "
            f"exec={qtde_monitoria_exec}, "
            f"erro_v8={qtde_erro_v8}", log_fp)
        log_console("[CLOSE] Encerramento controlado concluído.", log_fp)
        log_console("═" * 120, log_fp)


    except Exception as e:
        log_console(f"[BUG] Falha ao registrar shutdown: {e}", log_fp)
    sys.exit(1)
# ===================================================================================
# ===================================================================================
# ===================================================================================
# ===================================================================================



# ============================================================
#   BESTDEAL v2.7 — LIMIT → (parcial) MARKET restante + VERIFICAÇÃO
#   - nunca retorna None
#   - fecha "resto" quando LIMIT executa parcial
#   - no CLOSE: se sobrar Posição (p_amt), fecha o restante
# ============================================================

BD_VERSION = "BESTDEAL v2.7"

def bestdeal(ex, symbol, side, qty, operacao, rot_ler_var_binance, norm_symbol):
    """
    operacao ∈ {"open", "close"}
    - open  → deve terminar com posicao_aberta = True
    - close → deve terminar com posicao_aberta = False (fecha sobra se necessário)
    """

    side = side.upper().strip()
    if side not in ("BUY", "SELL"):
        safe_shutdown(f"[BD] Side inválido: {side}")

    try:
        qty = float(qty)
        if qty <= 0:
            safe_shutdown("[BD] Quantidade inválida recebida")
    except:
        safe_shutdown("[BD] Falha ao interpretar quantidade")

    operacao = operacao.lower().strip()
    if operacao not in ("open", "close"):
        safe_shutdown(f"[BD] operação inválida: {operacao}")

    log_console(f"[ BD : SOLICITAÇÃO] {operacao.upper()} | {side} {qty}", log_fp)

    # ------------------------------------------------------------
    # PREÇO ATUAL (apenas para cálculo do LIMIT / logs)
    # ------------------------------------------------------------
    try:
        ticker = ex.fetch_ticker(symbol)
        last = float(ticker["last"])
    except Exception as e:
        safe_shutdown(f"[BD] falha ao obter preço: {e}")

    # ------------------------------------------------------------
    # CÁLCULO DO LIMIT
    # ------------------------------------------------------------
    if "BUY" in side:
        limit_price = round(last * 0.9999, 12)
    else:
        limit_price = round(last * 1.0001, 12)



    log_console(f"[ BD : LIMIT] enviando ordem LIMIT | {side} @ {limit_price}", log_fp)

    total_filled = 0.0
    total_cost   = 0.0

    # ============================================================
    # 1) TENTAR LIMIT
    # ============================================================
    try:
        order = ex.create_order(
            symbol=symbol,
            type="limit",
            side=side.lower(),
            amount=qty,
            price=limit_price
        )
    except Exception as e:
        log_console(f"[ BD : ERRO] LIMIT falhou: {e}", log_fp)
        return _bd_market_fallback_v23(ex, symbol, side, qty, operacao, rot_ler_var_binance, norm_symbol)

    log_console("[ BD : WAIT] aguardando execução da ordem LIMIT por 3", log_fp)
    time.sleep(3)

    # ------------------------------------------------------------
    # Checar execução da LIMIT
    # ------------------------------------------------------------
    filled = 0.0
    remaining = qty
    avg = 0.0

    try:
        info = ex.fetch_order(order["id"], symbol)
        filled = float(info.get("filled", 0.0) or 0.0)
        avg = float(info.get("average", 0.0) or 0.0)
        # ccxt costuma trazer "remaining"
        remaining = float(info.get("remaining", max(qty - filled, 0.0)) or 0.0)
    except Exception as e:
        log_console(f"[ BD : ERRO] falha ao consultar order: {e}", log_fp)
        try:
            ex.cancel_order(order["id"], symbol)
        except:
            pass
        return _bd_market_fallback_v23(ex, symbol, side, qty, operacao, rot_ler_var_binance, norm_symbol)


# rótulo Binance-friendly
    preco_label = "Preço de Entrada" if operacao == "open" else "Preço Médio de Fecho"
    if filled > 0:
        log_console(f"[ BD : EXEC] LIMIT executada | qty={filled} | {preco_label}={avg}", log_fp)
        total_filled += filled
        total_cost   += filled * (avg if avg > 0 else last)

    # ------------------------------------------------------------
    # Se não executou tudo, cancela e manda MARKET do resto
    # ------------------------------------------------------------
    if remaining > 0:
        try:
            ex.cancel_order(order["id"], symbol)
        except:
            pass

        if filled > 0:
            log_console(f"[ BD : EXECUÇÃO PARCIAL] LIMIT parcial | filled={filled} | pendente={remaining} → MARKET", log_fp)
        else:
            log_console(f"[ BD : EXECUÇÃO PARCIAL] LIMIT parcial | filled=0.0 | pendente={remaining} → MARKET", log_fp)

        qty_mkt, price_mkt = _bd_market_once(ex, symbol, side, remaining, operacao)
        if qty_mkt > 0:
            total_filled += qty_mkt
            total_cost   += qty_mkt * (price_mkt if price_mkt > 0 else last)

    # ============================================================
    # VERIFICAÇÃO OBRIGATÓRIA BINANCE
    # ============================================================
    ok = _bd_verifica_estado_v23(operacao, rot_ler_var_binance, norm_symbol)

    # ============================================================
    # PATCH PRINCIPAL: CLOSE com sobra → fecha o que sobrou (p_amt)
    # ============================================================
    if "close" in operacao and not ok:
        # lê novamente e usa p_amt como fonte de verdade
        rot_ler_var_binance()
        global posicao_aberta, p_amt

        try:
            sobra = abs(float(p_amt or 0.0))
        except:
            sobra = 0.0

        if posicao_aberta and sobra > 0:
            # tenta respeitar precision do símbolo
            try:
                sobra = float(ex.amount_to_precision(symbol, sobra))
            except:
                pass


            if sobra > 0:
                log_console(f"[ BD : RESIDUAL] finalizando saldo residual via MARKET | amt_sobra={sobra}", log_fp)
                _bd_market_once(ex, symbol, side, sobra, operacao)
                ok2 = _bd_verifica_estado_v23("close", rot_ler_var_binance, norm_symbol)
                if not ok2:
                    safe_shutdown("[BD] Posição NÃO FECHOU após tentativa de fechar SOBRA")


    # se OPEN falhar na verificação, encerra (mantém seu padrão)
    if operacao == "open" and not ok:
        safe_shutdown("[BD] Posição NÃO ABRIU após execução")

    avg_exec = (total_cost / total_filled) if total_filled > 0 else 0.0
    return total_filled, avg_exec


def _bd_market_once(ex, symbol, side, qty, operacao):

    log_console(f"[ BD : MARKET] executando MARKET {side} qty={qty}", log_fp)
    try:
        o = ex.create_order(
            symbol=symbol,
            type="market",
            side=side.lower(),
            amount=qty
        )
    except Exception as e:
        safe_shutdown(f"[BD] MARKET falhou: {e}")

    qty_exec = float(o.get("filled") or o.get("amount") or 0.0)
    price_exec = float(o.get("average") or o.get("price") or 0.0)

    # rótulo Binance-friendly
    operacao = str(operacao).lower().strip()  # "open" | "close"
    preco_label = "Preço de Entrada" if operacao == "open" else "Preço Médio de Fecho"
    log_console(f"[ BD : EXEC] MARKET executada | qty={qty_exec} | {preco_label}={price_exec}", log_fp)

    return qty_exec, price_exec


def _bd_market_fallback_v23(ex, symbol, side, qty, operacao, rot_ler_var_binance, norm_symbol):
    qty_exec, price_exec = _bd_market_once(ex, symbol, side, qty, operacao)

    ok = _bd_verifica_estado_v23(operacao, rot_ler_var_binance, norm_symbol)

    if "close" in operacao and not ok:
        # tenta fechar sobra também
        rot_ler_var_binance()
        global posicao_aberta, p_amt

        try:
            sobra = abs(float(p_amt or 0.0))
        except:
            sobra = 0.0

        if posicao_aberta and sobra > 0:
            try:
                sobra = float(ex.amount_to_precision(symbol, sobra))
            except:
                pass

            if sobra > 0:
                log_console(f"[ BD : RESIDUAL] finalizando saldo residual via MARKET | amt_sobra={sobra}", log_fp)
                _bd_market_once(ex, symbol, side, sobra, operacao)
                ok2 = _bd_verifica_estado_v23("close", rot_ler_var_binance, norm_symbol)
                if not ok2:
                    safe_shutdown("[BD] Posição NÃO FECHOU após tentativa de fechar SOBRA")

    if "open" in operacao and not ok:
        safe_shutdown("[BD] Posição NÃO ABRIU após execução")

    return qty_exec, price_exec

def _bd_verifica_estado_v23(operacao, rot_ler_var_binance, norm_symbol):
    rot_ler_var_binance()

    global posicao_aberta

    if  "open" in operacao:
        if not posicao_aberta:
            log_console("[BD] Posição NÃO ABRIU após execução", log_fp)
            return False
    else:
        if posicao_aberta:
            log_console("[BD] Posição NÃO FECHOU após execução", log_fp)
            return False

    log_console(f"[ BD : OK] verificação  BINANCE consistente ({operacao})", log_fp)
    return True



def main(job_file):
    global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
    global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
    global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
    global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
    global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
    global salva_pvl, w_roy, familia_real
    global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
    global mudando_direcao
    global condicao, sentido, status
    global msg_logo, msg_input, msg_contexto
    global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
    global last_dir_change_ts, dir_confirm_count, qtde_vezes, risco_param, norm_symbol
    global _last_rde_snapshot, estado
    global roy_ref, ts_ref, margem_ref
    global info, t_micro_dir, t_micro_forca, t_md_anterior
    global rde_l1, rde_l2, rde_l3, rde_l4
    global info, t_dir_qualify_anterior, t_dir_qualify
    global linha01_anterior, linha02_anterior






    def rot_ler_var_binance():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol

        """
        ÚNICO PONTO de leitura da Exchange (VA + POSITION).
        Regra: tenta 3x. Se não conseguir, ENCERRA (segurança financeira).
        """
        # print("entrou rot_ler_var_binance - read_last_price")
        # 1) VA (Last Price) — já tem retry interno 3x
        r_lp = read_last_price(ex, norm_symbol, fallback=0.0)
        if (not isinstance(r_lp, dict)) or (r_lp.get("ok") is not True):
            motivo = f"[EXCHANGE] Falha ao ler VA após 3 tentativas (last price: {r_lp!r})"
            safe_shutdown(motivo)
            return
        d_lp = r_lp.get("d_last_price") or {}
        lp_VA_local = float(d_lp.get("lp_VA") or 0.0)
        if lp_VA_local <= 0.0:
            motivo = f"[EXCHANGE] VA inválido (<=0): {d_lp}"
            safe_shutdown(motivo)
            return None
        lp_VA = lp_VA_local
        # print(f"----------------------{lp_VA}---------------------------")

        # print("entrou rot_ler_var_binance - read_position")
        # 2) POSITION —
        posicao_aberta_anterior = posicao_aberta
        r = read_position(ex, norm_symbol, log_fp)
        # print(f"\n ============\n {r} \n ===================\n")

        if not r["ok"]:
            # entrou aqui significa que nao tem registro em Position
            # A ausência de regisro não quer dizer necessariamente um erro, apenas que nao esta em Position
            if posicao_aberta_anterior:   # qdo chegou tinha registro ?
                # chegou com a informação que a a Posição estava aberta
                print(f"\n ============\n {r} \n ===================\n")
                msg = f"([ERRO-1] Em Position, registro inválido para Posição em aberto: {norm_symbol}, {posicao_aberta}, {posicao_aberta_anterior}, VA={lp_VA}"
                safe_shutdown(msg)
            return

        #
        d = r["d_posicao"]
        posicao_aberta = d["posicao_aberta"]
        p_side_now = d["p_side_now"]
        p_amt      = d["p_amt"]
        p_entry    = d["p_entry"]
        p_mark     = d["p_mark"]
        p_upnl     = d["p_upnl"]
        p_notional = d["p_notional"]
        p_alav     = d["p_alav"]
        p_margem   = d["p_margem"]
        p_roy      = d["p_roy"]
        p_imr      = d["p_imr"]

        p_side_now = p_side_now.upper().strip()

        if p_mark > 0:
            print(f"-------------p_mark={p_mark}  VA={lp_VA} ------------------")
            lp_VA = p_mark


        # print(f"\n ============\n {r}\n ===================")


        # except Exception:
        #     msg = f"([ERRO-2] Em Position, registro inválido para Posição em aberto: {norm_symbol}, {posicao_aberta}, VA={lp_VA}"
        #     safe_shutdown(msg)
        return


    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_standbuy():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info

        if i: print("rot_standbuy                         470")
        try:    # STANDBY INTELIGENTE
            distancia = abs((lp_VA - mva) / mva) * 100.0 if mva != 0 else 1e9
            condicao = "VA ≥ MVA" if j_direcao == "LONG" else "VA ≤ MVA"
            sentido = "OK LONG" if j_direcao == "LONG" else "ALERTA SHORT"
            status = "→ ✅ área resgatável" if distancia >= j_resgate else ""
            emoji = "️" if distancia >= j_resgate else ""

            log_console(f"{emoji} STANDBY {sentido} ⏳ aguardando {condicao} ", log_fp)
            log_console(f"[STANDBY] VA={fr_val(lp_VA, atv,'va')} | MVA={fr_val(mva, atv, 'mva')} | Δ= {distancia:.2f}% | "
                        f"RESGATE= {j_resgate:>5.2f}% | {status}", log_fp)
        #
        except Exception as e:
            msg=(f"[ERRO] rot_standbuy  {type(e).__name__}: {e}")
            safe_shutdown(msg)
        return
    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_fechar_posicao():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info

        # ----------------------------------------------
        # 1. Reconstituindo margem e alavancagem
        w_margem = float(j_margem)     # margem original do JSON
        w_alav   = float(j_alav)       # alavancagem selecionada

        # ----------------------------------------------
        # 2. Reaplicação do lucro realizado (se ativada)
        if reaplicar:
            ajuste_realizado = p_upnl * 0.98       # reaplica só 98% do uPnL
            w_margem += ajuste_realizado

        # ----------------------------------------------
        # 3. Cálculo do novo notional
        w_notional = w_margem * w_alav

        # ----------------------------------------------
        # 4. Atualização REAL do realizado total e bankroll
        realized_total += p_upnl     # soma o uPnL positivo ou negativo
        bankroll += p_upnl           # bankroll só recebe o p_upnl, não o total acumulado

        # ====================== FECHA POSIÇÃO =============================

        side_close = "sell" if j_direcao == "LONG" else "buy"

        if reetrancia:              # SIGNIFICA QUE JÁ TINHA UMA POSIÇÃO ABERTA QDO INICIOU
            reetrancia = False      # passar aqui somente a primeira vez se for reentrância
            qty_to_close =  p_amt
            side_to_close = "sell" if j_direcao == "LONG" else "buy"
            # print("reentrancia")

        if side_close != side_to_close:
            msg=(f"[BUG] rot_fechar_posicao, side_close= {side_close}, side_to_close= {side_to_close}")
            safe_shutdown(msg)
            return

        qty_fechada = 0
        try:        # rot_fechar_posicao

            qty_to_close, price = bestdeal(ex, norm_symbol,
                        side_to_close,
                        qty_to_close,
                        operacao="close",                     # ou "close"
                        rot_ler_var_binance=rot_ler_var_binance,
                        norm_symbol=norm_symbol
                    )



        except Exception as e:
            msg=(f"[ERRO] rot_fechar_posicao : {type(e).__name__}: {e}")
            safe_shutdown(msg)
            return

        # print(qty_to_close, price)

        if posicao_aberta:
            safe_shutdown("[ERRO] rot_fechar_posicao: BESTDEAL NÃO FECHOU POSIÇÃO")
            return

        try:
            log_console(f"[BANKROLL] bankroll_atual={bankroll:.6f} | realized_pnl={realized_total:.6f}", log_fp)
            log_console(f"[REAL] FECHOU POSIÇÃO {side_close.upper()} FECHADA.  "
                        f"({j_symbol}), {j_direcao} enviada para STANDBY.\n", log_fp)

            if "[INFO] Alavancagem" in mensag_alav:
                # Ajusta alavancagem agora porque antes tinha uma Posição an aberto
                try:
                    ex.set_leverage(int(j_alav), norm_symbol)
                    mensag_alav = (f"[BUSINESS] EXCHANGE Alavancagem ajustada para: {j_alav}x em {norm_symbol}", log_fp)
                except Exception as e:
                    mensag_alav = (f"[BUSINESS] REINFO Alavancagem não é possivel reduzir com Posição aberta para: {norm_symbol}", log_fp)

        #
        except Exception as e:
            safe_shutdown(f"[ERRO] Falha na rot_fechar_Posição: {type(e).__name__}: {e}")
            return

        mva = lp_VA
        w_roy = j_roy_lucro
        coletar = False
        coletar_force = False
        j_ciclo = 3
        abriu_impressao = True
        return
    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_coletar():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info


        if i: print("rot_coletar                    590")

        #      É HORA DE coletar !   vai realizar o lucro   OU coletar force para MUDAR DE DIREÇÃO
        #------------------------------------------------------------------------------------------*


        if not coletar_force:
            log_console(f"[BS] Coleta habilitada: condição de lucro (ROY) favorável      | PVL={j_pvl:.2f}% | uPnl={p_upnl:.6f} ", log_fp)
            log_console(f"[COLETA]                                                    p_ROY= {p_roy:.3f}% >= ROY base= {w_roy:.3f}%  ", log_fp)
        else:
            if coletar_apedido_cliente:
                log_console(f"[BS] COLETA a pedido do cliente   | PVL={j_pvl:.2f}% | uPnl={p_upnl:.6f} ", log_fp)
            else:
                log_console(f"[BS] COLETA para mudar de Direção | PVL={j_pvl:.2f}% | uPnl={p_upnl:.6f} ", log_fp)
            #
            log_console(f"[COLETA]                                p_ROY= {p_roy:.3f}%  <=  {w_roy:.3f}% = ROY base", log_fp)
        #
        w_roy = p_roy
        coletar = True
        j_ciclo = 1                      # determina ciclo das proximas rodadas,

        try:
            while coletar:

                # time.sleep(j_ciclo)

                rot_ler_var_binance()

                if not posicao_aberta:
                    safe_shutdown(f"[ERRO] fecharam Posição manualmente, fora do fluxo previsto - {norm_symbol}")
                    return

                if not coletar_force:
                    # aqui é o coletar para realizar lucro
                    log_console(f"[COLETA] Execução de coleta: condição de lucro confirmada   p_ROY= {p_roy:.3f}%  >=  {w_roy:.3f}% = p_ROY anterior", log_fp)

                    if  p_roy >= w_roy:
                        w_roy = p_roy          # salva o p_roy anterior
                    else:
                        coletar = False        # chega de coletar vai fechar o que ja coletou
                    continue

                # aqui é o coletar forçado pra mudar de Direção

                if p_roy <=  0:

                    # ROY <= A ZERO
                    msg=("[COLETA] ROY ainda não positivo (p_ROY ≤ 0): ")

                    if  p_roy <= w_roy:
                        log_console(f"{msg}   p_ROY= {p_roy:.3f}%   <=    {w_roy:.3f}% = p_ROY anterior", log_fp)
                        coletar = False        # chega de coletar vai fechar o que ja coletou
                    else:
                        log_console(f"{msg}    p_ROY= {p_roy:.3f}%   >     {w_roy:.3f}% = p_ROY anterior", log_fp)
                        w_roy = p_roy           # salva o p_roy anterior
                        continue

                else:   # ROY > QUE ZERO

                    msg=("[COLETA] Monitorando ROY (p_ROY > 0) para possível coleta: ")

                    if  p_roy >= w_roy:
                        log_console(f"{msg}   p_ROY= {p_roy:.3f}%   >=   {w_roy:.3f}% = p_ROY anterior", log_fp)
                        w_roy = p_roy          # salva o p_roy anterior
                        continue
                    else:
                        log_console(f"{msg}   p_ROY= {p_roy:.3f}%    <    {w_roy:.3f}% = p_ROY anterior", log_fp)
                        coletar = False        # chega de coletar vai fechar o que ja coletou

        except Exception as e:
            msg=(f"[ERRO] rot_coletar: {type(e).__name__}: {e}")
            safe_shutdown(msg)

        coletar_force = False
        return
    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def  rot_abrir_posicao():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info

        try:
            # 1. Reconstituindo margem e alavancagem
            w_margem = float(j_margem)
            w_alav   = float(j_alav)

            # 2. Reaplicação do lucro realizado
            if reaplicar:
                ajuste_realizado = p_upnl * 0.98
                w_margem = (j_margem + ajuste_realizado)
                j_margem = w_margem

            # 3. Cálculo do novo notional
            w_notional = w_margem * w_alav

            # 4.  Cálculo da QTY
            qty = round(w_notional / lp_VA, 6)

            # 5. Ajuste de realized_total e bankrollS
            realized_total += p_upnl
            bankroll += p_upnl

            abriu_impressao = False
            side_open = "buy" if j_direcao == "LONG" else "sell"

            try:        # rot_abrir_posicao
                qty_exec: float = 0.0
                price: float = 0.0

                qty_to_close = 0.0
                price = 0.0
                qty_to_open = qty
                side_to_open = side_open

                qty_exec, price = bestdeal(
                            ex, norm_symbol,
                            side_to_open,
                            qty_to_open,
                            operacao="open",
                            rot_ler_var_binance=rot_ler_var_binance,
                            norm_symbol=norm_symbol
                        )

                if qty_exec <= 0 or price <= 0:
                    safe_shutdown("[BD] Falha ao abrir: Bestdeal retornou vazio/0")
                    return

                qty_to_close = qty_exec

                side_to_close = "sell" if j_direcao == "LONG" else "buy"
            except Exception as e:
                msg=(f"[ERRO] rot_abrir_posicao, chamada Bestdeal: {type(e).__name__}: {e}")
                safe_shutdown(msg)
                return

            log_console(f"[BS] ABRIU POSIÇÃO com QUANTIDADE= {qty_to_close}", log_fp)
            log_console(f"[BS] ORDEM ATENDIDA ({j_symbol})   {j_direcao}   ({side_open.upper()}) ", log_fp)
            abriu_impressao = True
            qtde_monitoria += 1
            qtde_monitoria_exec += 1
            j_ciclo = 3
        except Exception as e:
                msg=(f"[ERRO] rot_abrir_posicao: geral  {type(e).__name__}: {e}")
                safe_shutdown(msg)
        return
    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_resgate():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info

        if i: print("rot_resgate                            730")
        log_console(
                f"[REAL] VA={fr_val(lp_VA, atv,'va'):>8} | MVA={fr_val(mva, atv,'mva'):>8} | "
                f"Δ={distancia:>5.2f}% | RESGATE={j_resgate:>6.2f}% | "
                f"ROY={p_roy:<.1f}% | {j_direcao}", log_fp)
        log_console(f"[BUSINESS] RESGATE AVANT WAY  RETORNA AO PLAY ! ", log_fp)
        log_console(f"[BUSINESS] RESGATE ={j_resgate:.2f}% | Δ={distancia:.2f}% |", log_fp)
        mva = lp_VA
        return

    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_inicialização():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
        global info


        #               SYNC / REENTRÂNCIA
        # ===================================================================
        # print("rot_inicialização:")
        msg_direcao1    = ""
        if posicao_aberta:
            # ======== SYNC / REENTRÂNCIA ======== POSIÇÃO ABERTA  =======
            if p_side_now and p_side_now != j_direcao:
                msg_direcao1=(f"[WARN] Conflito de direção, prevalece Posição= {p_side_now}")
                j_direcao = p_side_now
            w_margem = float(p_margem) # esta margem aqui veio do position
            w_alav = float(p_alav)
            w_notional = p_notional

            mensag_modo = (f"[INFO] Modo de Margem permanece o mesmo, existe Posição aberta para {norm_symbol}")
        else:
            #====== SYNC / REENTRÂNCIA ========== POSIÇÃO FECHADA ==========
            w_margem = float(j_margem)      #  a margem Json
            w_alav   = j_alav
            w_notional = (w_margem * w_alav) # isto é = a (j_margem * j_alav)

            #   Garante SINGLE para Modo de Margem se Posição é fechada
            try:
                ex.set_margin_mode("isolated", norm_symbol)
                mensag_modo = (f"[EXCHANGE] Modo de Margem ajustado para ISOLADA {norm_symbol}")
            except Exception as e:
                mensag_modo = (f"[WARN] Falha ao definir para {norm_symbol} Modo de Margem: ISOLADA {e}")

        # os campos iniciados com w_ (work) podem vir do position como do Json
        mva = lp_VA
        bankroll = w_margem
        w_roy = j_roy_lucro

        qty = round(w_notional / lp_VA, 6)


        # - % do valor limite (VL)
        vl = mva * (1 - (j_pvl / 100.0)) if j_direcao == "LONG" else mva * (1 + (j_pvl / 100.0))

        # - Diagnóstico da Posição
        mensag_debug = ""
        try:
            pos_raw = ex.fetch_positions([norm_symbol])[0]
            mmode = pos_raw.get("marginMode", "unknown")
            lev = pos_raw.get("leverage", "unknown")
            contracts = pos_raw.get("contracts", pos_raw.get("positionAmt", "?"))
            mensag_debug = (
                f"[INFO] marginMode={mmode} "
                f"leverage={lev} contracts={contracts}"
            )
        except Exception:
            pass

        return
    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_cabeçalho():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol, risco_param
        global _last_rde_snapshot, estado
        global info, t_micro_dir, t_micro_forca


        if i: print("rot_cabeçalho                    ")

        msg_exec = "[EXECUÇÃO] APRESENTAÇÃO COM RESUMO GERAL DO MERCADO E DO NEGÓCIO"
        BOT_ID = os.getenv("BOT_ID", "BOT???")
        ENV_ID = os.getenv("ENV_ID", "env??")
        SUB = os.getenv("SUBACCOUNT", "?")
        MODO = os.getenv("MODO", "?")
        reetrancia = False
        coletar = False
        coletar_force = False
        coletar_apedido_cliente = False

        log_console("═" * 120, log_fp)
        if msg_logo  != "": log_console(msg_logo,  log_fp)
        if msg_input != "": log_console(msg_input,  log_fp)
        if msg_contexto != "": log_console(msg_contexto,  log_fp)
        if msg_exec != "": log_console(msg_exec,  log_fp)

        log_console("." * 120, log_fp)
        log_console(f"[AVANT WAY]                 {norm_symbol:<10}      Checkpoint {agora_stamp()}", log_fp)
        log_console(f"[ID:] BOT_ID= {BOT_ID}  -  ENV_ID= {ENV_ID}  -  SUB= {SUB}  -  MODO= {MODO}", log_fp)

        log_console("." * 120, log_fp)
        # === Linha 1: Dados INPUT ===
        log_console(f"[INPUT] |    Direção={j_direcao:<5} |  Margem= {j_margem:>7.2f}       | Alavancagem={j_alav:>5.1f}x | ", log_fp)
        # === Linha 2: Parâmetros operacionais ===
        log_console(f"[INPUT] |     PVL={j_pvl:>6.2f}%|  RESGATE= {j_resgate:>3.2f}%   | ROY LUCRO={j_roy_lucro:<2}%  |", log_fp)

        # === Linha 3: Situação dade INPUT ou  Posição ===
        if not posicao_aberta:
            qty_to_close = 0
            side_to_close = " "
            log_console(f"[INPUT] | Referência inicial criada: VA={fr_val(lp_VA, atv,'va')}    |  MVA={fr_val(mva, atv, 'mva')} "
                        f"| VL={fr_val(vl, atv, 'vl')}", log_fp)

        else:
            log_console("." * 120, log_fp)
            log_console(f"[♻️ REENTRÂNCIA] VA={fr_val(lp_VA, atv,'va')} |   MVA={fr_val(mva, atv, 'mva')} "
                        f"| VL={fr_val(vl, atv, 'vl')}     | Margem≈{p_margem:.2f} ", log_fp)
            log_console(f"[POSIÇÃO]     | Direção={p_side_now}   |   QTY={p_amt:.4f}    | Entrada={p_entry:.7f}  |", log_fp)
            log_console(f"[POSIÇÃO]     | Notional={p_notional:.4f}  |   uPnL={fr_val(p_upnl, atv, 'upnl')}  "
                        f"|ROY={p_roy:+.1f}%       | Alav={p_alav:.1f}x", log_fp)
            qtde_monitoria += 1
            reetrancia = True
            qty_to_close =  p_amt
            side_to_close = "buy" if j_direcao == "LONG" else "sell"
            log_console("." * 120, log_fp)
        log_console(f"[MONITOR] Margem considerada≈ {w_margem:.4f} | Alavancagem considerada= {w_alav:.1f}x", log_fp)
        log_console(mensag_alav,  log_fp)
        if mensag_modo  != "": log_console(mensag_modo,  log_fp)
        if msg_direcao  != "": log_console(msg_direcao,  log_fp)
        if msg_direcao1 != "": log_console(msg_direcao1,  log_fp)
        if mensag_debug != "": log_console(mensag_debug, log_fp)
        log_console(f"[MONITOR]  Rodando na versão: {__file__}", log_fp)

        log_console("." * 120, log_fp)
        log_console(f"[RDE_{RDE_VERSION}] IDENTIFICA  A  TENDÊNCIA,  DIREÇÃO  E  FORÇA  DESSAS  POTÊNCIAS ",log_fp)
        estado = "reentrância" if posicao_aberta else "standby"
        _last_rde_snapshot = " "
        rot_consultar_imprimir_logar_RDE()
        # _last_rde_snapshot = " "
        log_console("." * 120)

        log_console(f"[{BD_VERSION}]  NEGOCIA COMPRA E VENDA O BESTDEAL FAZ A GESTÃO COMERCIAL", log_fp)
        rot_ler_var_binance()
        if not posicao_aberta:
            log_console("[BS] STANDBY: aguardando uma oportunidade para a entrada ", log_fp )
            rot_standbuy()
            log_console("═" * 120, log_fp)
        else:
            log_console("═" * 120, log_fp)
            abriu_impressao = True
        rot_impressao_detalhamento()
        return
    # ======================================================================================================
    # ======================================================================================================
    def rot_consultar_imprimir_logar_RDE():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, risco_param, norm_symbol
        global _last_rde_snapshot, estado
        global info, t_dir_qualify_anterior, t_dir_qualify
        global rde_l1, rde_l2, rde_l3, rde_l4


        info = rde_v250(ex, norm_symbol)
        if not isinstance(info, dict):
            return {"ok": False, "err": f"RDE retornou não-dict: {info!r}"}

        # ===================== PATCH DISPLAY (RDE v250) =====================
        macro = info.get("macro", {}) or {}
        micro = info.get("micro", {}) or {}
        align = info.get("align", {}) or {}
        ag    = info.get("ag", {}) or {}
        prop  = info.get("prop", {}) or {}

        sig_macro_str = info.get("sig_macro_str", "?????")
        sig_micro_str = info.get("sig_micro_str", "?????")

        macro_dir = macro.get("dir", "N")
        micro_dir = micro.get("dir", "N")


        macro_forca = float(macro.get("strength_0_100", 0.0) or 0.0)
        micro_forca = float(micro.get("strength_0_100", 0.0) or 0.0)


        macro_clar  = float(macro.get("clarity_0_100", 0.0) or 0.0)
        micro_clar  = float(micro.get("clarity_0_100", 0.0) or 0.0)
        clar_geral  = round(macro_clar * 0.55 + micro_clar * 0.45, 1)

        phase = align.get("phase", "NUBLADO")
        aligned = int(align.get("aligned", 0) or 0)
        align_score = float(align.get("align_score_0_100", 0.0) or 0.0)
        diverg = float(align.get("divergence_0_100", 0.0) or 0.0)

        ag_lvl = int(ag.get("ag_lvl", 0) or 0)
        ag_pts = int(ag.get("ag_points", 0) or 0)
        ag_reasons = ",".join(ag.get("reasons", []) or [])
        if not ag_reasons:
            ag_reasons = "-"

        # propensões (0..100)
        p_dir   = prop.get("dir_hint", "N")
        p_open  = float(prop.get("open_0_100", 0.0) or 0.0)
        p_wait  = float(prop.get("wait_0_100", 0.0) or 0.0)
        p_close = float(prop.get("close_0_100", 0.0) or 0.0)
        p_flip  = float(prop.get("flip_0_100", 0.0) or 0.0)
        p_mred  = float(prop.get("margin_reduce_0_100", 0.0) or 0.0)
        p_madd  = float(prop.get("margin_add_0_100", 0.0) or 0.0)
        #
        r_direcao = p_dir       # RDE macro_dir

        # ==============================
        t_LIMIAR_MICRO_CHAVE = 65.0
        t_micro_forca = micro_forca
        t_micro_dir   = micro_dir
        t_macro_dir   = macro_dir


        t_micro_qualify = (t_micro_forca >= t_LIMIAR_MICRO_CHAVE) and (t_micro_dir in ("⬆️ LONG", "⬇️ SHORT"))
        # print(f" t_micro_dir, t_micro_forca  t_macro_dir, t_micro_qualify"  )
        # print(t_micro_dir, t_micro_forca, t_macro_dir, t_micro_qualify)

        if t_micro_qualify:             #  qualificação
            t_dir_qualify = t_micro_dir # o micro dir se qualificou
            if t_dir_qualify_anterior != t_dir_qualify:
                log_console(f"[MONITOR] TF:30/15/5/3/1m | t_micro_forca={t_micro_forca:5.1f} Micro qualificado {t_dir_qualify} ", log_fp)
        else:
            t_dir_qualify = t_macro_dir # Micro não se qualificou
            if t_dir_qualify_anterior != t_dir_qualify:
                log_console(f"[MONITOR] TF:1D/6h/4h/1h/30m  | {t_dir_qualify} ", log_fp)

        t_dir_qualify_anterior = t_dir_qualify
        #

        r_direcao = t_dir_qualify

        # ===== FIM NOVAS =



        # Linha 1: sinais + macro/micro
        linha1 = (
            f"[RDE] MACRO 1D/6h/4h/1h/30m  "
            f"({macro_dir}:{macro_forca:5.1f}) {sig_macro_str}"
        )

        # Linha 2: alinhamento + agitação + propensões
        linha2 = (
            f"[RDE250] MICRO 30m/15m/5m/3m/1m "
            f"({micro_dir}:{micro_forca:5.1f}) {sig_micro_str}"
        )
        linha3 = (
            f"[RDE250] ⚖️ ALN={aligned} {phase} "
            f"A={align_score:5.1f} Dv={diverg:5.1f} "
            f"AG={ag_lvl} CLAR={clar_geral:5.1f} | "
            f"PROP({p_dir}) O={p_open:5.1f} W={p_wait:5.1f} "
            f"C={p_close:5.1f} F={p_flip:5.1f}"
        )

        # ============================================================
        # --- PATCH: SINCRONISMO (PLANO -> FATO) no MICRO ---
        ms = info.get("micro_sync_hit_pct", None)

        micro_hits   = info.get("micro_sync_hits", None)
        micro_misses = info.get("micro_sync_misses", None)
        micro_neut   = info.get("micro_sync_neut", None)

        # no seu RDE v255 isto existe:
        micro_sync_str = info.get("micro_sync_str", None)  # ex: "30m:S->L:NO ..."

        # PLACAR = quantos TF entraram no placar (hits+misses)
        placar = None
        if (micro_hits is not None) and (micro_misses is not None):
            placar = int(micro_hits) + int(micro_misses)

        # contagens, se existirem
        if all(x is not None for x in (micro_hits, micro_misses, micro_neut)):
            cnt = f"| ✅{micro_hits} ❌{micro_misses} ⚪{micro_neut}"
        else:
            cnt = ""

        # detalhes por TF (string já pronta vinda do RDE)
        det = f"| ({micro_sync_str})" if micro_sync_str else ""

        # PLACAR (se existir)
        placar_str = f"PLACAR={placar}   | " if placar is not None else ""

        if ms is None:
            linha4 = f"[RDE250] {placar_str} MICRO_SYNC=n/a   {cnt} {det}".replace("  ", " ").strip()
        else:
            linha4 = f"[RDE250] {placar_str} MICRO_SYNC={ms:5.1f}%    {cnt}   {det}".replace("  ", " ").strip()
        # --- FIM PATCH ---

        # ======== REGRA DA LINHA 4 (telemetria sob demanda) ========

        LIMIAR_DV = 60.0  # ajuste fino conforme sua sensibilidade

        if _last_rde_snapshot == " ":
            rde_l1 = " "
            rde_l2 = " "
            rde_l3 = " "
            rde_l4 = " "

        rde_lines = (linha1, linha2, linha3, linha4)
        if rde_lines != _last_rde_snapshot:
            rde_l1 = " "            #testes
            rde_l2 = " "
            rde_l3 = " "
            rde_l4 = " "
            if rde_l1 != linha1:
                log_console(linha1, log_fp)
                rde_l1 = linha1

            if rde_l2 != linha2:
                log_console(linha2, log_fp)
                rde_l2 = linha2

            if rde_l3 != linha3:
                log_console(linha3, log_fp)
                rde_l3 = linha3

            # if aligned == 0 or diverg > LIMIAR_DV or ag_lvl >= 2 or phase != "NEUTRO" or _last_rde_snapshot == " ":
            if rde_l4 != linha4:
                log_console(linha4, log_fp)
                rde_l4 = linha4

            if _last_rde_snapshot != " ":
                print()
            _last_rde_snapshot = rde_lines


        return info

# =================== FIM PATCH DISPLAY (RDE v250) ===================
    # def _info_ok(info: dict) -> bool:

        if not isinstance(info, dict):
            return False
        # chaves mínimas que provam que veio o pacote do RDE
        must = ("sig_macro_str", "sig_micro_str", "trend", "dir_now")
        return all(k in info and info.get(k) not in (None, "", "?????") for k in must)

    # def safe_consultar_info_rde(attempts=3, sleep_sec=0.6):
    #     global info

    #     last = None
    #     for n in range(1, attempts + 1):
    #         last = rot_consultar_imprimir_logar_RDE()  # sua função atual
    #         if _info_ok(last):
    #             return {"ok": True, "info": last}
    #         time.sleep(sleep_sec)
    #     return {"ok": False, "err": f"RDE INFO inválido após {attempts} tentativas: {last!r}", "info": {}}


    # import time
    MARGEM_STEP = 0.25          # +/-25%
    ROY_EVOL_MIN = 0.8          # ex: +0.8% de evolução mínima
    ROY_JANELA_SEC = 3600       # 1h
    CONTRA_MICRO_MAX = 55       # acima disso, micro muito contra
    AGITADO_POINTS_MIN = 6      # exemplo: agitado relevante (depende do teu scoring)

    # estado simples (memória local)
    roy_ref = None
    ts_ref  = None
    margem_ref = None


    # Estado interno por ativo (não precisa arquivo; simples e suficiente por enquanto)
    _GESTAO = {}  # {symbol: {"ts0":..., "roy0":..., "last_roy":..., "pend_alav":..., "pend_margem":...}}

    def _st(symbol):
        global info
        if symbol not in _GESTAO:
            _GESTAO[symbol] = {
                "ts0": 0.0,
                "roy0": None,
                "last_roy": None,
                "pend_alav": None,     # só aplica quando NÃO há posição
                "pend_margem": None,   # sugestão/objetivo
                "last_info": None,
            }
        return _GESTAO[symbol]
        # parâmetros simples (depois refinamos)

    def bs_acao_margem_e_protecao(info, posicao_aberta, p_roy, p_upnl, j_margem, j_resgate):
        """
        Retorna uma ação: "NONE" | "DEPOSITAR" | "RESGATAR" | "FECHAR"
        E motivo textual.
        """
        global roy_ref, ts_ref, margem_ref

        trend   = info.get("trend", "N")
        dir_now = info.get("dir_now", "N")
        ponto   = info.get("ponto", "?")
        contra_micro = float(info.get("contra_micro_pct", 0.0) or 0.0)
        ag_points = info.get("ag_points", info.get("ag_point", 0) or 0)

        agora = time.time()

        # inicializa referência quando abre posição
        if posicao_aberta and (ts_ref is None):
            ts_ref = agora
            roy_ref = float(p_roy or 0.0)
            margem_ref = float(j_margem)
            return "NONE", "[BS] referência de ROY iniciada"

        # se não tem posição, zera refs
        if not posicao_aberta:
            ts_ref = None
            roy_ref = None
            margem_ref = None
            return "NONE", "[BS] standby"

        # 1) alerta/ação de proteção por mudança de direção “à vista”
        # (ponto/contra_micro/agitado como heurística simples)
        if contra_micro >= CONTRA_MICRO_MAX or ag_points >= AGITADO_POINTS_MIN:
            # aqui você pode escolher: resgatar ou fechar
            if p_upnl <= 0:
                return "FECHAR", f"[BS] proteção: contra_micro={contra_micro:.0f}% AG={ag_points} ponto={ponto}"
            else:
                return "RESGATAR", f"[BS] reduzir risco: contra_micro={contra_micro:.0f}% AG={ag_points} ponto={ponto}"

        # 2) estagnação de ROY: se não evoluiu o mínimo em X tempo => fecha
        if roy_ref is not None and ts_ref is not None:
            delta_t = agora - ts_ref
            delta_roy = float(p_roy or 0.0) - float(roy_ref)

            if delta_t >= ROY_JANELA_SEC and delta_roy < ROY_EVOL_MIN:
                return "FECHAR", f"[BS] ROY estagnado: +{delta_roy:.2f}% em {delta_t/60:.0f}min"

        # 3) se está indo bem e alinhado (macro+micro), dá pra reforçar margem (opcional)
        if p_upnl > 0 and trend in ("LONG","SHORT") and dir_now == trend and contra_micro < 25:
            return "DEPOSITAR", f"[BS] reforço controlado: trend={trend} dir_now={dir_now} contra_micro={contra_micro:.0f}%"

        return "NONE", "[BS] sem ação"


    def rot_gestao_cliente_e_margem(
        *,
        delta_roy_min=1.0,         # “pelo menos X%”
        janela_sec=3600,           # “durante X tempo” (1h)
        fator_margem=0.25,         # +/-25%
        contra_micro_alert=60.0,   # acima disso, avisar “mercado virando”
        micro_gap_alert=15.0,      # gap micro baixo -> sinal fraco / risco de “morno”
        auto_mode=True,            # por ora: assume que cliente deixou no automático
    ):
        global posicao_aberta, p_margem, p_roy, p_upnl
        global j_alav, j_margem, coletar_force, estado, norm_symbol, familia_real
        global info




        # 1) Sempre atualiza leitura do RDE e imprime telemetria “ouro”
        # info = rot_consultar_imprimir_logar_RDE()  # deve retornar dict info (se hoje não retorna, ajusta p/ retornar)
        # info = rot_consultar_imprimir_logar_RDE() or {}
        # if not isinstance(info, dict):
        #     info = {}

        st = _st(norm_symbol)

        # r = safe_consultar_info_rde(attempts=3, sleep_sec=0.6)
        # if not r["ok"]:
        #     safe_shutdown(f"[RDE] INFO falhou: {r['err']}")
        #     return
        info = r["info"]


        st["last_info"] = info

        trend   = info.get("trend", "N")
        dir_now = info.get("dir_now", "N")
        ponto   = info.get("ponto", "?")
        macro_s = info.get("sig_macro_str", "?????")
        micro_s = info.get("sig_micro_str", "?????")
        macro_gap = float(info.get("macro_gap_pct", 0.0) or 0.0)
        micro_gap = float(info.get("micro_gap_pct", 0.0) or 0.0)
        contra_micro = float(info.get("contra_micro_pct", 0.0) or 0.0)
        ag_points = info.get("ag_points", info.get("ag_point", None))

        # “clareza” (não conserta na marra: só deriva do que veio do RDE)
        macro_N_pct = float(info.get("macro_N_pct", 0.0) or 0.0)
        micro_N_pct = float(info.get("micro_N_pct", 0.0) or 0.0)
        clar_macro = round(100.0 - macro_N_pct, 1)
        clar_micro = round(100.0 - micro_N_pct, 1)
        clar_geral = round((clar_macro * 0.55) + (clar_micro * 0.45), 1)
        log_console(
            f"[GESTAO] trend={trend} dir_now={dir_now} ponto={ponto} | "
            f"MACRO={macro_s} gap={macro_gap:.0f}% (clar={clar_macro:.0f}%) | "
            f"MICRO={micro_s} gap={micro_gap:.0f}% (clar={clar_micro:.0f}%) | "
            f"contraµ={contra_micro:.0f}% AG={ag_points} | CLAR={clar_geral:.0f}%",
            log_fp
        )
        return info

        # # 2) Sinais para “informar o cliente que o mercado está mudando”
        # #    (por ora: só loga; depois plugamos “modo cliente”/perguntas)
        # if contra_micro >= contra_micro_alert or micro_gap <= micro_gap_alert:
        #     log_console(
        #         f"[ALERTA] Sinais de mudança: contraµ={contra_micro:.0f}% micro_gap={micro_gap:.0f}% | "
        #         f"Se quiser cancelar: CTRL+C | ou comando (pppp) conforme seu padrão.",
        #         log_fp
        #     )

        # # 3) Regra de alavancagem: NUNCA muda com posição aberta
        # #    Se você calcular “nova_alav_demandada” em outro lugar, guarde como pendência
        # # Exemplo (placeholder): nova_alav_demandada = j_alav
        # nova_alav_demandada = j_alav  # troque pela sua fonte real

        # if posicao_aberta:
        #     if nova_alav_demandada != j_alav:
        #         st["pend_alav"] = nova_alav_demandada
        #         log_console(
        #             f"[ALAV] Posição aberta: alavancagem NÃO será alterada agora. "
        #             f"Fica pendente para próxima abertura: {j_alav} → {st['pend_alav']}",
        #             log_fp
        #         )
        # else:
        #     # aplica pendência ao entrar em “modo sem posição”
        #     if st["pend_alav"] is not None and st["pend_alav"] != j_alav:
        #         j_alav = st["pend_alav"]
        #         log_console(f"[ALAV] Aplicando alav pendente (sem posição): j_alav={j_alav}", log_fp)
        #         st["pend_alav"] = None
        #         # >>> aqui entraria o ajuste real na exchange (comentado por enquanto)
        #         # ex.set_leverage(j_alav, norm_symbol)

        # # 4) Gestão de ROY / Margem / Fechamento (mínimo)
        # if not posicao_aberta:
        #     # zera janela quando não há posição
        #     st["ts0"] = 0.0
        #     st["roy0"] = None
        #     st["last_roy"] = None
        #     return

        # # Se entrou agora com posição aberta e ainda não iniciou janela
        # now = time.time()
        # if st["ts0"] == 0.0:
        #     st["ts0"] = now
        #     st["roy0"] = float(p_roy or 0.0)
        #     st["last_roy"] = float(p_roy or 0.0)
        #     log_console(f"[ROY] Janela iniciada: ROY0={st['roy0']:+.2f}% | janela={janela_sec}s", log_fp)
        #     return

        # # Atualiza evolução
        # roy_now = float(p_roy or 0.0)
        # evol = roy_now - float(st["roy0"] or 0.0)
        # st["last_roy"] = roy_now

        # # 4.1) Se não evolui o mínimo até o fim da janela → recomenda fechar
        # if (now - st["ts0"]) >= janela_sec and evol < delta_roy_min:
        #     log_console(
        #         f"[ROY] Não evoluiu o mínimo: evol={evol:+.2f}% (min={delta_roy_min:+.2f}%) em {janela_sec//60}min | "
        #         f"Recomendação: FECHAR para buscar outro ativo. uPnL={p_upnl:.4f} ROY={roy_now:+.2f}%",
        #         log_fp
        #     )

        #     if auto_mode:
        #         log_console("[AUTO] Executando fechamento por ROY estagnado (auto_mode=True).", log_fp)
        #         # rot_fechar_posicao()
        #         coletar_force = True
        #         rot_coletar()
        #         rot_fechar_posicao()
        #         familia_real = True

        #         # após fechar, janela reinicia no próximo ciclo
        #         st["ts0"] = 0.0
        #         st["roy0"] = None
        #         st["last_roy"] = None
        #         return info
        #     else:
        #         log_console("[CLIENTE] Se deseja fechar agora: digite pppp (ou seu comando padrão).", log_fp)
        #         return

        # # 4.2) Ajuste simples de margem (+/-25%) guiado por situação
        # # Heurística simples:
        # # - se contra_micro muito alto e ROY negativo → +margem (protege) OU fechar
        # # - se contra_micro muito baixo e ROY positivo → pode reduzir margem (libera capital)
        # # (sem mexer na exchange ainda; só “objetivo” e log)

        # if contra_micro >= 70 and roy_now < 0:
        #     alvo = round(float(p_margem) * (1.0 + fator_margem), 6)
        #     st["pend_margem"] = alvo
        #     log_console(
        #         f"[MARGEM] Proteção: contraµ alto e ROY<0 → sugerindo +{int(fator_margem*100)}% "
        #         f"margem {p_margem:.4f} → {alvo:.4f} (gancho comentado).",
        #         log_fp
        #     )
        #     # >>> Gancho real (comentado)
        #     # BestDeal("update_margin", symbol=norm_symbol, target_margin=alvo)

        # if contra_micro <= 25 and roy_now > 0:
        #     alvo = round(float(p_margem) * (1.0 - fator_margem), 6)
        #     st["pend_margem"] = alvo
        #     log_console(
        #         f"[MARGEM] Otimização: contraµ baixo e ROY>0 → sugerindo -{int(fator_margem*100)}% "
        #         f"margem {p_margem:.4f} → {alvo:.4f} (gancho comentado).",
        #         log_fp
        #     )
        #     # >>> Gancho real (comentado)
        #     # BestDeal("update_margin", symbol=norm_symbol, target_margin=alvo)

        # # 5) Gancho para compra/venda parcial (comentado, como você pediu)
        # # Exemplo: se ROY bateu X% e ponto/micro a favor, realizar parcial:
        # # if roy_now >= 2.5 and ponto == "A":
        # #     log_console("[PARCIAL] Condição de realização parcial atendida (gancho).", log_fp)
        # #     # BestDeal("parcial_close", symbol=norm_symbol, pct=0.25)

        # # ----------------------------------------------------------
        # # ✅ efetiva a mudança de direção (uma vez só, com anti-reentrada imediata)
        # # ----------------------------------------------------------
        # if familia_real:
        #     log_console(f"[BUSINESS] MUDANDO DE DIREÇÃO", log_fp)
        #     estado  = "mudanca"
        #     rot_consultar_imprimir_logar_RDE()

        #     # mudando_direcao = 0
        #     j_direcao = r_direcao

        #     # # ✅ arma o standby sem igualdade (evita “abriu na mesma hora”)
        #     if "LONG" in j_direcao:
        #         mva = lp_VA * (1.0 + EPS_REENTRY)
        #     else:  # SHORT
        #         mva = lp_VA * (1.0 - EPS_REENTRY)

        #     # # ✅ registra cooldown
        #     # last_dir_change_ts = time.time()

        #     # ✅ chama de verdade (e não quebra se o nome variar)
        #     try:
        #         rot_standbuy()
        #     except Exception:
        #         pass

        #     familia_real = False
        #     return

    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================
    def rot_controle_direcao():
        global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
        global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
        global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
        global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
        global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
        global salva_pvl, w_roy, familia_real
        global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
        global mudando_direcao
        global condicao, sentido, status
        global msg_logo, msg_input, msg_contexto
        global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
        global last_dir_change_ts, dir_confirm_count, qtde_vezes, risco_param,  norm_symbol
        global _last_rde_snapshot, estado
        global info


        # -------------------------
        # parâmetros do “anti-churning”
        # -------------------------
        DIR_CONFIRM_N = 3            # precisa confirmar N vezes (sem Posição)
        DIR_COOLDOWN_SEC = 20        # após trocar direção, espera X segundos pra trocar de novo
        EPS_REENTRY = 0.00015        # 0.015%: evita reentrada no mesmo preço (igualdade)

        #    Evita loop infinito / CPU 100% quando sinal é fraco
        # ----------------------------------------------------------
        risco_param = 3
        estado = "negociando" if posicao_aberta else "standby"

        rot_consultar_imprimir_logar_RDE()

        # ----------------------------------------------------------
        # Se não mudou direção → zera contadores do modo FECHADO
        # ----------------------------------------------------------
        if j_direcao == r_direcao:
            dir_confirm_count = 0
            if mudando_direcao > 7:
                log_console(f"[BUSINESS] A DIREÇÃO ATUAL SERÁ MANTIDA {j_direcao} ")
            mudando_direcao = 0
            return

        if r_direcao not in ("LONG", "SHORT"):
            return

        # ----------------------------------------------------------
        # ✅ Cooldown: não deixa trocar direção em sequência (oscilações)
        # ----------------------------------------------------------
        agora = time.time()
        if (agora - last_dir_change_ts) < DIR_COOLDOWN_SEC:
            return

        # ----------------------------------------------------------
        # DAQUI PRA BAIXO assume que “poderia” mudar de direção
        # ----------------------------------------------------------
        if posicao_aberta:
            # (mantém sua lógica existente)
            mudando_direcao += 1
            # j_ciclo = 3

            if mudando_direcao == 1:
                log_console(f"[BUSINESS] MUDANÇA DE DIREÇÃO A VISTA, DE= {j_direcao} PARA= {r_direcao} | uPnL={fr_val(p_upnl, atv, 'upnl'):<11} |  p_ROY={p_roy:>6.1f}%", log_fp)

            if mudando_direcao == 10:
                log_console(f"[BUSINESS] Se deseja cancelar, digite :  ctrl + c ", log_fp)
            else:
                j_ciclo = 2

            if mudando_direcao > 15:
                log_console(f"[BUSINESS] o sistema tomará as medidas necessarias para proteger o seu capital", log_fp)
                log_console(f"[BUSINESS] Hora de FECHAR POSIÇÃO para mudar de DIREÇÃO | uPnL={p_upnl:.4f} | ROY={p_roy:+.1f}%", log_fp)
                coletar_force = True
                rot_coletar()
                rot_fechar_posicao()
                familia_real = True
            else:
                # não muda direção ainda; segura direção atual
                r_direcao = j_direcao
                if mudando_direcao == 2:
                    log_console(f"[BUSINESS] ORIENTA Digitando: pppp o sistema fechará esta Posição", log_fp)
                j_ciclo = 2

        else:
            # ----------------------------------------------------------
            # ✅ debounce quando não há Posição: exige N confirmações seguidas
            # ----------------------------------------------------------
            dir_confirm_count += 1
            if dir_confirm_count < DIR_CONFIRM_N:
                return

            dir_confirm_count = 0
            familia_real = True

        # ----------------------------------------------------------
        # ✅ efetiva a mudança de direção (uma vez só, com anti-reentrada imediata)
        # ----------------------------------------------------------
        if familia_real:
            log_console(f"[BUSINESS] MUDANDO DE DIREÇÃO", log_fp)
            estado  = "mudanca"
            rot_consultar_imprimir_logar_RDE()

            mudando_direcao = 0
            j_direcao = r_direcao

            rot_standbuy()
            familia_real = False
            return
        return

    # ======================================================================================================
    # ======================================================================================================
    # ======================================================================================================

    def rot_impressao_detalhamento():        # ======= IMPRESSÃO_DO_DETALHAMENTO =======
        global cont, abriu_impressao, posicao_aberta, norm_symbol, linha01_anterior, linha02_anterior
        atv = norm_symbol
        cont += 1
        if cont > 0 or abriu_impressao:
            if posicao_aberta:
                linha01=(
                    f"[REAL] VA={fr_val(lp_VA, atv,'va'):>8} | MVA={fr_val(mva, atv,'mva'):>8} | "
                    f"VL={fr_val(vl, atv, 'vl'):>8} | uPnL={fr_val(p_upnl, atv, 'upnl'):<11} | "
                    f"ROY={p_roy:>5.1f}%  |{j_direcao}")
                if linha01 != linha01_anterior:
                    log_console(linha01, log_fp)
                    linha01_anterior = linha01
                linha02 = " "
            else:
                linha02=(
                    f"[REAL] VA={fr_val(lp_VA, atv,'va'):>8} | MVA={fr_val(mva, atv,'mva'):>8} | "
                    f"Δ={distancia:>5.2f}% | RESGATE={j_resgate:>6.2f}% | "
                    f"ROY={p_roy:<.1f}% | {j_direcao}")
                if linha02 != linha02_anterior:
                    log_console(linha02, log_fp)
                    linha02_anterior = linha02
                linha01 = " "
            cont = 1
            abriu_impressao = False
            return
        return

# ======================================================================================================
# ======================================================================================================
# ======================================================================================================

    msg_logo = "[START] LOGO"

    _banner()

    # --- carrega job (JSON) -------------------------------------
    with open(job_file, "r", encoding="utf-8") as f:
        job = json.load(f)

        # --- Validação rígida dos campos obrigatórios ---------------
        campos_obrigatorios = ["symbol", "margem", "alavancagem", "roy_lucro", "pvl", "resgate", "modo"]
        for campo in campos_obrigatorios:
            if campo not in job:
                log_console(f"[ERRO] Campo obrigatório ausente no job: '{campo}'.")
                log_console("[ABORTADO] O Avanti exige que todos os campos estejam definidos no JSON.")
                sys.exit(1)

        # --- Descompacta campos do json -------------------------------
        j_symbol    = str(job.get("symbol")).strip().upper()

        j_direcao   = ""
        j_margem    = float(job.get("margem"))
        j_alav      = int(job.get("alavancagem"))

        j_ciclo     = 3
        j_roy_lucro = float(job.get("roy_lucro") or 0.0)  # é a % do ROY para realizar Lucro
        j_pvl       = float(job.get("pvl"))             # é a % limite da distância entre VA e MVA, qdo Posição é True
        j_pvl       = round(float(j_pvl), 4)

        j_resgate   = float(job.get("resgate") or 0.0)     # é a % limite da distância entra VA e MVA, qdo Posição é False)
        j_modo_raw  = str(job.get("modo", "")).strip().upper()

        if j_modo_raw not in ["REAL", "REAPLICAR", "DEBUG"]:
            log_console(f"[ERRO] Valor inválido para 'modo': {j_modo_raw!r}. Use apenas REAL")
            sys.exit(1)
        modo = j_modo_raw
        reaplicar = False
        if modo != "REAL":
            if modo == "REAPLICAR":
                reaplicar = True
            else:
                i = True # DEBUG IMPRIME OU NÃO
        modo = "REAL"

        msg_input= "[INPUT] LOAD E CONSISTÊNCIA DOS PARAMETROS DE CUSTOMIZAÇÕES"
        mudando_direcao = 0
        realized_total = 0
        side_close = " "
        side_to_close = " "


        # ========   EXCHANGE E LOG ========
        # ex = get_exchange()
        ex = get_exchange_wrapper()


        norm_symbol = normalize_symbol_for_usdm(j_symbol)
        pretty = compact_symbol_for_print(norm_symbol)
        log_path = log_path_for(pretty)
        atv = norm_symbol


        r_direcao = ""
        t_md_anterior = " "
        _last_rde_snapshot = " "
        risco_param = 3
        t_micro_qualify: str = " "


        estado = "start"
        rot_consultar_imprimir_logar_RDE()
        # ===== NOVAS (TESTE DO MONITOR) =====

        if r_direcao not in ("LONG", "SHORT"):                # short long standby neutro
            safe_shutdown(f"[RDE] CANCELADO POR FALTA DE DIREÇÃO na rotina RDE {r_direcao}")
        #
        j_direcao = r_direcao       # doravante o operador não informa mais a direção a que RDE determina
        #
        try:
            ex.set_leverage(int(j_alav), norm_symbol)
            mensag_alav = (f"[EXCHANGE] Alavancagem ajustada para: {j_alav}x em {norm_symbol}")
        except Exception as e:
            mensag_alav = (f"[INFO] Alavancagem não é possivel reduzir com Posição aberta para: {norm_symbol}")

        msg_contexto = "[CONTEXTO] captando informacoes MERCADO PARA CABEÇALHO"


    with open(log_path, "a", encoding="utf-8") as log_fp:

        rot_ler_var_binance()

        rot_inicialização()

        rot_cabeçalho()


        # ======== LOOP PRINCIPAL ===========

        try:
            while True:
                time.sleep(j_ciclo)
                j_ciclo = 2                         # determina a proxima rodada,

                rot_ler_var_binance()

                # ============= ATUALIZA MVA E PVL  ==========
                if j_direcao not in ("LONG", "SHORT"):
                    safe_shutdown(f"[BUG] DIREÇAO DE j_direção= {j_direcao} ESTA COMPROMETIDA")
                if "LONG" in j_direcao:
                    if lp_VA > mva:    mva = lp_VA
                else:  # SHORT
                    if lp_VA < mva:    mva = lp_VA
                vl = mva * (1 - (j_pvl / 100.0)) if j_direcao == "LONG" else mva * (1 + (j_pvl / 100.0))

                if posicao_aberta:
                # ====================================================================================
                #       POSIÇÃO ABERTA  I          1) fechar Posição por Coleta        OU
                #       há  tres        I          2) fechar Posição por VL  >  lp_VA  OU
                #       possibilidades  I          3) renviar para ==> STANDBY
                # =====================================================================================
                    if p_roy >= j_roy_lucro:   # esta na hora de coletar ?
                        log_console(f"[EXECUÇÃO] FECHANDO POSIÇÃO, REALIZANDO LUCRO COM ROY ", log_fp)
                        rot_coletar()          # a rot_coletar ao final já !
                        rot_fechar_posicao()
                        rot_standbuy()               # guarda nova oportunidade para fazer negocio

                    else:

                        chegou_no_limite = (lp_VA <= vl) if j_direcao == "LONG" else (lp_VA >= vl)
                        if chegou_no_limite:
                            log_console(f"[EXECUÇÃO] FECHANDO POSIÇÃO, POR LIMITE CUSTOMIZADO COM PVL", log_fp)
                            rot_fechar_posicao()
                            rot_standbuy()               # guarda nova oportunidade para fazer negocio


                else: # POSIÇÃO ESTÁ FECHADA

                # ====================================================================================
                #       POSIÇÃO FECHADA  I          1)  abrir Posição porque  lp_VA >= MVA
                #       há  duas         I          2)  abrir Posição por resgate
                #       possibilidades   I
                # ====================================================================================
                    distancia = abs((lp_VA - mva) / mva) * 100.0 if mva != 0 else 1e9
                    if distancia >= j_resgate:
                        # ABRI POSIÇÃO POR RESGATE / REVERSÃO
                        log_console(" ", log_fp)
                        log_console(f"[EXECUÇÃO] ABRINDO POSIÇÃO POR RESGATE", log_fp)
                        rot_resgate()
                        rot_abrir_posicao()
                    else:
                        abrir_posicao = (lp_VA >= mva) if j_direcao == "LONG" else (lp_VA <= mva)
                        if abrir_posicao:
                            log_console(" ", log_fp)
                            log_console(f"[EXECUÇÃO] Abertura de Posição: condição VA (valor atual) favorável", log_fp)
                            rot_abrir_posicao()

                # ====================================================================================

                rot_impressao_detalhamento()


                estado = "negociando" if posicao_aberta else "standby"
                rot_controle_direcao()  # EXECUTA INDEPENDE DA POSIÇÃO ABERTA OU FECHADA

                # rot_gestao_cliente_e_margem(
                #     janela_sec=3600,           # “durante X tempo” (1h)
                #     fator_margem=0.25,         # +/-25%
                #     contra_micro_alert=60.0,   # acima disso, avisar “mercado virando”
                #     micro_gap_alert=15.0,      # gap micro baixo -> sinal fraco / risco de “morno”
                #     auto_mode=True)



                # ---- atalhos manuais ----
                # COLETAR A PEDIDO DO CLIENTE
                if keyboard.is_pressed('p'):
                    log_console(f"[EXECUÇÃO] FECHANDO POSIÇÃO, A PEDIDO DO CLIENTE", log_fp)
                    coletar_force = True
                    coletar_apedido_cliente = True
                    rot_coletar()               # a rot_coletar  ao final já:  rot_fechar_posicao()
                    coletar_apedido_cliente = False
                    rot_fechar_posicao()
                    rot_standbuy()               # guarda nova oportunidade para fazer negocio
                    mudando_direcao = 0
                    log_console("[BS] FECHOU POSIÇÃO, para cancelar digite:[CTRL+C], senão enter", log_fp)
                    input("--------------- no aguardo da sua decisão ---------------")



                if keyboard.is_pressed('w'):
                    i = not i

        # ============================================================
        # ERRO GERAL DENTRO DO LOOP PRINCIPAL
        # ============================================================
        except Exception as e:
            safe_shutdown(f"[ERRO FATAL] Exceção inesperada dentro do loop principal: {type(e).__name__}: {e}")
            return

        # ============================================================
        # FINALIZAÇÃO MANUAL
        # ============================================================
        except KeyboardInterrupt:
            safe_shutdown("[USUÁRIO] Encerrado manualmente pelo operador (CTRL+C).")
            return

        # ============================================================
        # CRASH TOTAL
        # ============================================================
        except Exception as e:
            log_console("═══════════════════════════════", log_fp)
            log_console(" CRASH GERAL DO AVANTI", log_fp)
            log_console("═══════════════════════════════", log_fp)
            log_console(f"Erro: {type(e).__name__}: {e}", log_fp)

            try:
                log_console(f"Bankroll final={bankroll:.6f} | PnL={realized_total:.4f}", log_fp)
            except:
                log_console("Totais indisponíveis.", log_fp)

            safe_shutdown("[FATAL] O AVANT WAY encerrou devido a erro inesperado.")

# -------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        log_console("Uso: python core\\monitor_v70_50.py jobs\\<arquivo>.json")
        sys.exit(1)
    main(sys.argv[1])
