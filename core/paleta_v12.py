# paleta_v12.py
# ==================================================
# 🎨 PALETA AVANTI (Monitor + Melhor Compra)
# ==================================================
import re

# ====== (v4.1.0) ======
# ====== 🌈 Paleta Avanti da Alegria, Saúde e Paz (v4.1.0) ======
ANSI_RESET   = "\033[0m"
ANSI_RED     = "\033[38;5;196m"   # Vermelho paixão
ANSI_GREEN   = "\033[38;5;82m"    # Verde esperança
ANSI_YELLOW  = "\033[38;5;226m"   # Amarelo ouro
ANSI_BLUE    = "\033[38;5;39m"    # Azul confiança
ANSI_PURPLE  = "\033[38;5;201m"   # Roxo sabedoria
ANSI_CYAN    = "\033[38;5;45m"    # Azul-claro harmonia
ANSI_WHITE   = "\033[38;5;15m"    # Branco serenidade
ANSI_ORANGE  = "\033[38;5;208m"   # Laranja entusiasmo

HIGHLIGHTS_MONITOR = [
    (re.compile(r'\bABRIU POSI[ÇC][AÃ]O\b', re.I),      ANSI_GREEN  + "💚 ABRIU POSIÇÃO"      + ANSI_RESET),
    (re.compile(r'\bFECHOU POSI[ÇC][AÃ]O\b', re.I),     ANSI_RED    + "❤️‍🔥 FECHOU POSIÇÃO"   + ANSI_RESET),
    (re.compile(r'\bCOLET(A|OU|AR)\b', re.I),           ANSI_ORANGE + "📦 COLETA"             + ANSI_RESET),
    (re.compile(r'\bREENTR[ÂA]NCIA\b', re.I),           ANSI_PURPLE + "♻️ REENTRÂNCIA"        + ANSI_RESET),
    (re.compile(r'\bCAVALO DE PAU\b', re.I),            ANSI_CYAN   + "🐎 CAVALO DE PAU"       + ANSI_RESET),
    (re.compile(r'\bROY\b', re.I),                      ANSI_YELLOW + "💰 ROY"                + ANSI_RESET),
    (re.compile(r'\bLONG\b', re.I),                     ANSI_GREEN  + "⬆️LONG"               + ANSI_RESET),
    (re.compile(r'\bSHORT\b', re.I),                    ANSI_RED    + "⬇️SHORT"              + ANSI_RESET),
    (re.compile(r'\bSTOP\b', re.I),                     ANSI_RED    + "🛑 STOP"               + ANSI_RESET),
    (re.compile(r'\bVL\b', re.I),                       ANSI_RED    + "🛑 VL"                 + ANSI_RESET),
    (re.compile(r'\bVA\b', re.I),                       ANSI_YELLOW + "⭐ VA"                 + ANSI_RESET),
    (re.compile(r'\bPVL\b', re.I),                      ANSI_BLUE   + "🧭 PVL"                + ANSI_RESET),
    (re.compile(r'\bMVA\b', re.I),                      ANSI_CYAN   + "📈 MVA"                + ANSI_RESET),
    (re.compile(r'\bWARN(ING)?\b', re.I),               ANSI_YELLOW + "⚠️ WARN"               + ANSI_RESET),
    (re.compile(r'\bMONITOR(ANDO|AMENTO)?\b', re.I),    ANSI_BLUE   + "📡 MONITOR"            + ANSI_RESET),
    (re.compile(r'\bBANKROLL\b', re.I),                 ANSI_CYAN   + "🏦 BANKROLL"           + ANSI_RESET),
    (re.compile(r'\bRESGATE\b', re.I),                  ANSI_ORANGE + "🛟 RESGATE"            + ANSI_RESET),
    (re.compile(r'\bREAL\b', re.I),                     ANSI_WHITE  + "⚙️ REAL"               + ANSI_RESET),
]
HIGHLIGHTS_ANALISE = [
    (re.compile(r'\bPre[çc]o M[ée]dio de Fecho\b', re.I), ANSI_PURPLE + "🎯 Preço Médio de Fecho" + ANSI_RESET),
    (re.compile(r'\bPre[çc]o de Entrada\b', re.I),     ANSI_PURPLE + "🎯 Preço de Entrada" + ANSI_RESET),
    (re.compile(r'\bqty\b', re.I),                     ANSI_PURPLE + "🎯 Quantidade" + ANSI_RESET),
    (re.compile(r'\bBINANCE\b', re.I),                 ANSI_ORANGE + "📊 BINANCE"           + ANSI_RESET),
    (re.compile(r'\bSUGEST(ÃO|AO)\b', re.I),           ANSI_ORANGE + "💡 SUGESTÃO"         + ANSI_RESET),
    (re.compile(r'\bROMPIMENTO\b', re.I),              ANSI_RED    + "⚡ ROMPIMENTO"       + ANSI_RESET),
    (re.compile(r'\bLIMIT\b', re.I),                   ANSI_YELLOW + "🎯 LIMIT"            + ANSI_RESET),
    (re.compile(r'\bMARKET\b', re.I),                  ANSI_GREEN  + "🚀 MARKET"           + ANSI_RESET),
    (re.compile(r'\bBS\b', re.I),                      ANSI_CYAN   + "🕒 BS"               + ANSI_RESET),
    (re.compile(r'\bSINAL(IS)?\b', re.I),              ANSI_WHITE  + "📶 SINAL"            + ANSI_RESET),
    (re.compile(r'\bRDE\b', re.I),                     ANSI_YELLOW + "⭐ RDE"              + ANSI_RESET),
    (re.compile(r'\bTEND[ÊE]NCIA\b', re.I),            ANSI_BLUE   + "🌊 TENDÊNCIA"        + ANSI_RESET),
    (re.compile(r'\bCOMPRA\b', re.I),                  ANSI_GREEN  + "🟢 COMPRA"           + ANSI_RESET),
    (re.compile(r'\bVENDA\b', re.I),                   ANSI_RED    + "🔴 VENDA"            + ANSI_RESET),
    (re.compile(r'\bBD:\b', re.I),                     ANSI_PURPLE + "💥 BD:"         + ANSI_RESET),
    (re.compile(r'\bMICRO\b', re.I),                   ANSI_RED   + "MICRO"          + ANSI_RESET),
    (re.compile(r'\bMACRO\b', re.I),                   ANSI_BLUE    + "MACRO"      + ANSI_RESET),
]


# --------------------------------------------
# 🧩 União lógica (as duas tabelas juntas)
# --------------------------------------------
HIGHLIGHTS = HIGHLIGHTS_MONITOR + HIGHLIGHTS_ANALISE
