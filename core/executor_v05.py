# executor_v05.py — núcleo AW (sem preco_ref, sem FUP)
# Regras:
# - AW decide por ROY + OK do RDE (no DB)
# - last_price só existe dentro do BESTDEAL (para LIMIT)
# - grava "pacote coligado" quando muda sensor (roy/mark vão junto mas não disparam)

import os
import time
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from ccxt import binanceusdm

# ============================================================
# ENV / RAIZ
# ============================================================
load_dotenv()
RAIZ = os.getenv("RAIZ") or os.getcwd()

# DB (se você já usa AW_V1_DB, ok; se não, cai no padrão)
DB_PATH = os.getenv("AW_V1_DB") or os.getenv("DB_PATH") or str(Path(RAIZ) / "db" / "aw_v1.db")

# ============================================================
# LOG
# ============================================================
LOG_DIR = Path(RAIZ) / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
log_fp = str(LOG_DIR / "executor_v05.log")  # sempre existe

def log_console(msg: str, fp: str = None) -> None:
    ts = datetime.now().strftime("%Y%m%d %H%M%S")
    line = f"[{ts}] {msg}"
    print(line)
    fp = fp or log_fp
    try:
        with open(fp, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        # não travar o bot por causa de log
        pass

def safe_shutdown(msg: str, code: int = 1) -> None:
    try:
        log_console(msg, log_fp)
    finally:
        raise SystemExit(code)

# ============================================================
# Imports do projeto (DB / Tools)
# ============================================================
from db_aw_v1 import (
    db_get_campeoes_wo,
    db_get_rde_ok,
    db_upsert_pos_if_changed,  # (ou db_insert_pos_if_changed) – ajuste conforme seu db_aw_v1.py
    db_log_aw,
)

# normalize_symbol_for_usdm pode estar em tools_v12 (como você vinha usando)
from tools_v12 import normalize_symbol_for_usdm

# Paleta é opcional (não pode quebrar o executor)
try:
    from paleta_v12 import HIGHLIGHTS
except Exception:
    HIGHLIGHTS = []

def colorize(msg: str) -> str:
    # se HIGHLIGHTS tiver regex/subs, aplica; se não, retorna normal
    try:
        out = msg
        for pat, repl in HIGHLIGHTS:
            out = pat.sub(repl, out)
        return out
    except Exception:
        return msg

# ============================================================
# Tabela de ocorrências ROY (em %)
# ============================================================
ROY_STEPS: List[Tuple[float, float]] = [
    (0.25, 3.0),   # gatilho_roy_pct, upgrade_pct_orcamento
    (0.60, 3.5),
    (2.50, 5.0),
]

MAX_ATIVOS_EM_NEGOCIO = 5
SLEEP_S = 60

# ============================================================
# Exchange wrapper (simples, correto)
# ============================================================
class BinanceUSDM:
    """
    Wrapper leve:
    - mantém .exchange (ccxt)
    - adiciona get_candle_data() (útil pro RDE no futuro)
    - encaminha qualquer outro atributo pra ccxt via __getattr__
    """
    def __init__(self, ex):
        self.exchange = ex

    def __getattr__(self, name):
        return getattr(self.exchange, name)

    def get_candle_data(self, symbol, timeframe="1h", limit=200):
        try:
            return self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        except Exception as e:
            log_console(f"[ERRO] get_candle_data falhou {symbol} tf={timeframe}: {e}", log_fp)
            return []

def get_exchange_wrapper() -> BinanceUSDM:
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
    except Exception as e:
        safe_shutdown(f"[ERRO] get_exchange_wrapper: {e}")

    return BinanceUSDM(ex_raw)

# ============================================================
# Boot rápido (pra você enxergar que está vivo)
# ============================================================
log_console(f">>> BOOT executor_v05 | RAIZ={RAIZ}", log_fp)
log_console(f">>> DB_PATH={DB_PATH}", log_fp)




def _safe_float(x, default=0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


# ============================================================
#   BESTDEAL v3.0  — LIMIT → (parcial) MARKET restante + VERIFICAÇÃO
#   copia 30jan26
# ========================================================

BD_VERSION = "BESTDEAL v3.0"

print(BD_VERSION)

# from monitor_v600 import
# import time

def garantir_isolated_e_alav(ex, symbol, alav, log_fp=None):
    # 1) garantir mercados carregados (se você ainda não chamou em outro lugar)
    try:
        ex.load_markets()
    except Exception:
        pass

    # 2) margin mode: isolated
    try:
        ex.set_margin_mode("isolated", symbol)
        # log_console(f"[EX] MarginMode=ISOLATED ok ({symbol})", log_fp)
    except Exception as e:
        # log_console(f"[EX] WARN: não consegui set_margin_mode isolated ({symbol}): {e}", log_fp)
        pass

    # 3) leverage
    try:
        ex.set_leverage(int(alav), symbol)
        # log_console(f"[EX] Alav={alav} ok ({symbol})", log_fp)
    except Exception as e:
        # log_console(f"[EX] WARN: não consegui set_leverage ({symbol}): {e}", log_fp)
        pass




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
                ok2 = _bd_verifica_estado_v23("close", read_last_price, norm_symbol)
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


def bestdeal_upgrade_margin(ex, symbol, pct, orcamento_usdt, log_fp=None):
    """
    pct: ex 3.0 significa +3% do orçamento
    por ora: apenas retorna o 'amount' calculado e deixa o executor decidir chamar modo REAL.
    """
    amount = round((orcamento_usdt * (pct/100.0)), 8)
    return {"ok": True, "mode": "LOG", "action": "UPGRADE", "amount": amount}

def bestdeal_downgrade_margin(ex, symbol, pct, orcamento_usdt, log_fp=None):
    amount = round((orcamento_usdt * (pct/100.0)), 8)
    return {"ok": True, "mode": "LOG", "action": "DOWNGRADE", "amount": amount}



w_symbol: str = "TURBOUSDT"


norm_symbol = normalize_symbol_for_usdm(w_symbol)

def main_loop(ex, db_path: str, orcamento_usdt: float, boia_usdt: float):

    log_console("ENTREI NO MAIN_LOOP", log_fp)


    # estado em memória por ativo (AW pode “tocar” 3..5 sem pirar o rate limit)
    st: Dict[str, Dict[str, Any]] = {}  # norm_symbol -> {"upgrade_idx": int, "ligado": bool ...}
    print("entrei 2  no main_loop")


    while True:
        campeoes = db_get_campeoes_wo(db_path)  # [(symbol, dir_wo), ...]
        print("1111")
        campeoes = campeoes[:20]  # segurança
        print("2222")
        # escolhe até N ativos (simples)
        ativos_alvo = [s for s, _ in campeoes][:MAX_ATIVOS_EM_NEGOCIO]
        print(f"333333  ativos_alvo={ativos_alvo} symbol{symbol}")
        for symbol in ativos_alvo:
            if symbol not in st:
                st[symbol] = {"upgrade_idx": 0}  # 0 = não tem boia ainda

            # 1) ler posição na Binance
            r_pos = read_position(ex, symbol)
            d = (r_pos.get("d_posicao") or {}) if isinstance(r_pos, dict) else {}

            pos_aberta = bool(d.get("posicao_aberta"))
            p_side_now = str(d.get("p_side_now", "")).upper().strip()
            p_amt      = _safe_float(d.get("p_amt"), 0.0)
            p_entry    = _safe_float(d.get("p_entry"), 0.0)
            p_mark     = _safe_float(d.get("p_mark"), 0.0)
            p_upnl     = _safe_float(d.get("p_upnl"), 0.0)
            p_margem   = _safe_float(d.get("p_margem"), 0.0)
            p_alav     = _safe_float(d.get("p_alav"), 0.0)
            p_roy      = _safe_float(d.get("p_roy"), 0.0)  # % (ex: -0.9288)

            # 2) gravar snapshot no DB (sensor NÃO inclui roy/mark/upnl)
            sensor = dict(
                posicao_aberta=int(pos_aberta),
                p_side_now=p_side_now,
                p_amt=p_amt,
                p_entry=p_entry,
                p_margem=p_margem,
                p_alav=p_alav,
            )
            extras = dict(
                p_mark=p_mark,
                p_upnl=p_upnl,
                p_roy=p_roy,
            )
            db_upsert_pos_if_changed(db_path, symbol, sensor, extras)

            # 3) Se NÃO tem posição: abrir “boia” (mínimo)
            if not pos_aberta:
                # AW não precisa de preço aqui: boia é valor fixo em USDT (ex: 2..5)
                # BESTDEAL internamente vai pegar last_price e abrir LIMIT ou MARKET.

                # garantir_isolated_e_alav(ex, symbol, alav=5, log_fp=log_fp)
                # gpt isso nao garante  porque havera outros ativos com posição aberta

                bestdeal(ex, symbol, side, qty, "open", read_last_price, norm_symbol)
                ok_open = bestdeal(ex, symbol, boia_usdt)
                if ok_open:
                    st[symbol]["upgrade_idx"] = 1
                    db_log_aw(db_path, symbol, "OPEN_BOIA", f"boia_usdt={boia_usdt}")
                continue

            # 4) Se tem posição: avaliar upgrades por ROY + OK do RDE
            idx = int(st[symbol].get("upgrade_idx") or 0)
            if idx <= 0:
                # posição aberta mas AW perdeu estado? assume que já é boia e começa no 1
                st[symbol]["upgrade_idx"] = 1
                idx = 1

            # se já passou por todas, nada a fazer
            if idx > len(ROY_STEPS):
                continue

            gatilho_roy, upgrade_pct = ROY_STEPS[idx - 1]
            if p_roy >= gatilho_roy:
                # checa OK do RDE no DB
                rde_ok = db_get_rde_ok(db_path, symbol)  # 0/1 ou False/True
                if not rde_ok:
                    db_log_aw(db_path, symbol, "UPGRADE_BARRADO_RDE", f"roy={p_roy:.4f}% idx={idx}")
                    continue

                # calcula valor do upgrade em USDT baseado no orçamento
                add_usdt = (upgrade_pct / 100.0) * float(orcamento_usdt)

                # executa upgrade (margem)
                ok_up = bestdeal_upgrade_margin(ex, symbol, add_usdt)
                if ok_up:
                    db_log_aw(db_path, symbol, "UPGRADE_OK", f"idx={idx} roy={p_roy:.4f}% +{add_usdt:.2f}usdt")
                    st[symbol]["upgrade_idx"] = idx + 1
                else:
                    db_log_aw(db_path, symbol, "UPGRADE_FALHOU", f"idx={idx} add_usdt={add_usdt:.2f}")

            # 5) (depois) downgrade — você já definiu a regra inversa usando as mesmas chaves
            # Por ora deixamos preparado mas desligado.

        time.sleep(SLEEP_S)
if __name__ == "__main__":
    log_console(">>> BOOT executor_v04")

    ex = get_exchange_wrapper()
    ex.load_markets()

    # DB
    db_path = os.getenv("AW_DB_PATH") or r"C:\python-projetos\1226_aw\db\aw_v1.db"

    # Parâmetros iniciais (ajusta depois)
    orcamento_usdt = float(os.getenv("AW_ORCAMENTO_USDT") or "100")
    boia_usdt      = float(os.getenv("AW_BOIA_USDT") or "5")

    log_console(">>> chamando main_loop")
    main_loop(ex, db_path=db_path, orcamento_usdt=orcamento_usdt, boia_usdt=boia_usdt)




















# if __name__ == "__main__":
#     print(">>> BOOT executor_v04")

#     # ex
#     ex = get_exchange_wrapper()
#     if not ex:
#         safe_shutdown("[BOOT] get_exchange_wrapper retornou None")

#     try:
#         ex.load_markets()
#     except Exception as e:
#         safe_shutdown(f"[BOOT] falha no load_markets: {e}")

#     # DB_PATH / parametros
#     # (se você já lê do .env, use seus nomes; abaixo é exemplo)
#     db_path = os.getenv("DB_PATH") or r"C:\python-projetos\1226_aw\db\aw_v1.db"
#     orcamento_usdt = float(os.getenv("ORCAMENTO_USDT") or "100")
#     boia_usdt = float(os.getenv("BOIA_USDT") or "5")

#     print(">>> chamando main_loop")


    # global coletar, i, abriu_impressao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
    # global qtde_erro_v8, qtde_ordem_aguardar, qtde_ordem_nao_exec, qtde_monitoria, qtde_monitoria_exec
    # global log_fp, j_direcao, j_margem, j_alav, j_ciclo, j_roy_lucro, j_pvl, j_resgate, modo, distancia, cont
    # global posicao_aberta, p_side_now, p_amt, p_entry, p_mark, p_upnl, p_notional, p_alav, p_margem, p_roy, p_imr
    # global mensag_debug, r, d, tipo, preco_limite, motivo, mensag_alav, msg_direcao, msg_direcao1
    # global salva_pvl, w_roy, familia_real
    # global qty_to_close, side_to_close, side_close, reetrancia, hora_fechar_posicao, coletar_force, coletar_apedido_cliente
    # global mudando_direcao
    # global condicao, sentido, status
    # global msg_logo, msg_input, msg_contexto
    # global r_direcao, r_forca, r_motivo, r_absdif, r_rei, r_rainha, r_principe, r_regente, r_escudeiro
    # global last_dir_change_ts, dir_confirm_count, qtde_vezes, norm_symbol
