import os
from dotenv import load_dotenv
import ccxt

load_dotenv()

def build_exchange_readonly():
    api_key = os.getenv("BINANCE_API_KEY", "")
    api_secret = os.getenv("BINANCE_API_SECRET", "")

    ex = ccxt.binanceusdm({
        "apiKey": api_key,
        "secret": api_secret,
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    })
    return ex

def safe_fetch_last_price(ex, symbol: str) -> float:
    t = ex.fetch_ticker(symbol)
    return float(t.get("last") or t.get("close") or 0.0)

def fetch_position_snapshot(ex, symbol: str) -> dict:
    """
    Retorna snapshot simples; se não houver posição, has_pos=False.
    """
    try:
        poss = ex.fetch_positions([symbol])
        if not poss:
            return {"symbol": symbol, "has_pos": False}

        p = poss[0]
        contracts = float(p.get("contracts") or 0.0)
        side = p.get("side") or ("long" if contracts > 0 else "short" if contracts < 0 else "none")

        return {
            "symbol": symbol,
            "has_pos": abs(contracts) > 0.0,
            "contracts": contracts,
            "side": side,
            "entryPrice": p.get("entryPrice"),
            "unrealizedPnl": p.get("unrealizedPnl"),
            "liquidationPrice": p.get("liquidationPrice"),
            "markPrice": p.get("markPrice"),
            "marginMode": p.get("marginMode"),
            "leverage": p.get("leverage"),
        }
    except Exception as e:
        return {"symbol": symbol, "error": str(e), "has_pos": False}
