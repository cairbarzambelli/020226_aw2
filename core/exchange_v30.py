# base exchange_v14.py
#=================================================================================================
# ============================================================
# 🏦 EXCHANGE_V58 — Interface segura com a Binance (v5.8)
# ------------------------------------------------------------
# Padrão Avanti rev. t_1.0
# Camada de comunicação direta com a exchange (Binance / Bybit)
# ------------------------------------------------------------
# Convenções:
#   d_ = dicionário
#   p_ = posição
#   lp_ = last price
# ============================================================
import threading
import time

# from tools_v12 import log_console
from monitor_v600 import log_console







class BinanceUSDM:
    def __init__(self, ex):
        self.exchange = ex

    # Proxy: redireciona tudo para self.exchange
    def __getattr__(self, name):
        return getattr(self.exchange, name)

    # Candle Data (usado pelo RDE v71)
    def get_candle_data(self, symbol, timeframe="1h", limit=200):
        try:
            return self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        except Exception as e:
            print(f"[ERRO] get_candle_data falhou para {symbol} tf={timeframe}: {e}")
            return []

    # Chamadas compatíveis com
    def read_last_price(self, symbol):
        return read_last_price(self.exchange, symbol)

    def read_position(self, symbol):
        return read_position(self.exchange, symbol)


# ============================================================
# LAST PRICE - MODELO NOVO (DICIONÁRIO) v5.8
# ============================================================

def read_last_price(ex, symbol, f_log_fp=None, fallback=None, timeout_single=12.0):
    global coletar, i, abriu_posicao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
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
    global last_dir_change_ts, dir_confirm_count, qtde_vezes

    result = {}
    inicio = time.time()

    for tentativa in range(3):
        try:
            def fetch_with_timeout():
                try:
                    result["data"] = ex.fetch_ticker(symbol)
                except Exception as e:
                    result["error"] = e

            t = threading.Thread(target=fetch_with_timeout)
            t.start()
            t.join(timeout_single)

            if t.is_alive():
                log_console(f"[WATCHDOG] {symbol}: travou >{timeout_single:.1f}s", f_log_fp)
                return {
                    "ok": False,
                    "d_last_price": {
                        "lp_ativo": symbol,
                        "lp_VA": float(fallback or 0.0),
                        "lp_stamp": time.strftime("%d-%m-%Y %H:%M:%S"),
                    }
                }

            if "error" in result:
                raise result["error"]

            t_data = result.get("data", {}) or {}
            lp_va = float(t_data.get("last") or t_data.get("close") or 0.0)

            if lp_va <= 0.0:
                log_console(f"[WARN] {symbol}: preço 0.0 tentativa {tentativa+1}/3 — aguardando...", f_log_fp)
                time.sleep(2)
                continue

            return {
                "ok": True,
                "d_last_price": {
                    "lp_ativo": symbol,
                    "lp_VA": lp_va,
                    "lp_stamp": time.strftime("%d-%m-%Y %H:%M:%S"),
                }
            }

        except Exception as e:
            log_console(f"[ERRO] {symbol} safe_fetch_last_price: {e}", f_log_fp)
            time.sleep(2)

        if time.time() - inicio > timeout_single * 3:
            break

    return {
        "ok": False,
        "d_last_price": {
            "lp_ativo": symbol,
            "lp_VA": float(fallback or 0.0),
            "lp_stamp": time.strftime("%d-%m-%Y %H:%M:%S"),
        }
    }


# ============================================================
# POSIÇÃO - SNAPSHOT MODERNO v5.81 (CORRIGIDO E HARMONIZADO)
# ============================================================

def _d_posicao_vazia() -> dict:
    global coletar, i, abriu_posicao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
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
    global last_dir_change_ts, dir_confirm_count, qtde_vezes



    """Retorna uma estrutura padrão quando não há posição."""
    return {
        "posicao_aberta": False,
        "p_side_now": "",
        "p_amt": 0.0,
        "p_entry": 0.0,
        "p_mark": 0.0,
        "p_upnl": 0.0,
        "p_notional": 0.0,
        "p_alav": 0.0,
        "p_margem": 0.0,
        "p_roy": 0.0,
        "p_imr": 0.0,
    }



def read_position(ex, norm_symbol, f_log_fp=None):
    global coletar, i, abriu_posicao, mensag_modo, qty, lp_VA, mva, vl, bankroll, realized_total, w_alav, w_margem, w_notional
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
    global last_dir_change_ts, dir_confirm_count, qtde_vezes


    # ============================================================
    # 0) TENTATIVA DE BUSCAR POSIÇÃO
    # ============================================================
    try:
        positions = ex.fetch_positions([norm_symbol])
    except Exception as e:
        log_console(f"[ERRO] positions {norm_symbol}: {e}", f_log_fp)
        return {"ok": False, "d_posicao": _d_posicao_vazia()}

    pos = None
    for p in positions or []:
        if p.get("symbol") == norm_symbol:
            pos = p
            break

    # Se não há posição → retorno padrão
    if not pos:
        j_ciclo = 5
        # print("saida 1 : registro sem o minimo  necessario para o trabalho")
        # print("if not pos: ")
        # print("-----------------------------------------------------------")
        return {"ok": True, "d_posicao": _d_posicao_vazia()}

    # ============================================================
    # 1) EXTRAÇÃO BRUTA DOS CAMPOS
    # ============================================================
    info = pos.get("info", {}) or {}


    p_side_now =  (pos.get("side") or info.get("positionSide") or "").upper()

    # quantidade original (p_amt_base)
    p_amt = float(pos.get("contracts") or info.get("positionAmt") or 0.0)

    # entry price informado pela Binance
    p_entry = float(pos.get("entryPrice") or info.get("entryPrice") or 0.0)

    # preço mark
    p_mark = float(pos.get("markPrice") or info.get("markPrice") or 0.0)

    # lucro não realizado
    p_upnl = float(pos.get("unrealizedPnl") or info.get("unRealizedProfit") or 0.0)

    # Margem
    margem_raw = pos.get("initialMargin") or info.get("initialMargin")
    p_margem = float(margem_raw) if margem_raw else 0.0

    # IMR (margem inicial)
    p_imr = float(info.get("initialMarginRate") or 0.01)

    # notional fornecido, se existir
    p_notional = float(
        pos.get("notional")
        or info.get("notional")
        or (p_entry * p_amt if p_entry and p_amt else 0.0)
    )

    # alavancagem, se vier
    p_alav = pos.get("leverage") or info.get("leverage")
    p_alav = float(p_alav) if p_alav not in (None, "", "None") else 0.0

    # # Se não tiver o minimo necessário melhor abortar
    # -----------------------------------------------
    if p_notional == 0 or p_amt == 0 or p_margem == 0:
        print("saida 2 : registro sem o minimo  necessario para o trabalho")
        print("if p_notional == 0 or p_amt == 0 or p_margem == 0:")
        print("-----------------------------------------------------------")
        return {"ok": True, "d_posicao": _d_posicao_vazia()}

    # RECONSTRUÇÃO: se necessario
    # -----------------------------------------------=

    # ENTRY
    if p_entry == 0:
        p_entry = p_notional / p_amt

    # ALAVANCAGEM
    if p_alav == 0:
        p_alav = p_notional / p_margem

    # MARK
    if p_mark == 0:
        p_mark = lp_VA

    # uPnL
    if p_upnl == 0:
        if "LONG" in p_side_now:
            p_upnl = (p_mark - p_entry) * p_amt
        else:
            p_upnl = (p_entry- p_mark) * p_amt

    # ROY (Return on Margin)
    p_roy = (p_upnl / p_margem * 100.0)

    # 5) NORMALIZAÇÃO (harmonia)
    # -----------------------------------------------=
    p_entry = round(p_entry, 6)
    p_amt = round(p_amt, 6)
    p_margem = round(p_margem, 6)
    p_alav = round(p_alav, 4)
    p_notional = round(p_notional, 6)
    p_roy = round(p_roy, 4)

    # ============================================================
    # 6) MONTAGEM DO DICIONÁRIO FINAL
    # ============================================================

    d_pos = {
        "posicao_aberta": True,
        "p_side_now": p_side_now,
        "p_amt": p_amt,
        "p_entry": p_entry,
        "p_mark": p_mark,
        "p_upnl": p_upnl,
        "p_notional": p_notional,
        "p_alav": p_alav,
        "p_margem": p_margem,
        "p_roy": p_roy,
        "p_imr": p_imr,
    }

    return {
        "ok": True,
        "d_posicao": d_pos,
    }
