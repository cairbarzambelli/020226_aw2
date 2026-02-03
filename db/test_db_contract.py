from db_aw2 import (
    db_put_campeao_wo, db_put_rde, db_put_pos,
    db_get_ult_campeoes, db_get_rde_ok, db_log
)

# logs
db_log("TEST", "CONTRACT", "START", "teste de contrato DB")

# WO
print("WO insert 1:", db_put_campeao_wo("BTCUSDT", "LONG"))
print("WO insert 2 (igual):", db_put_campeao_wo("BTCUSDT", "LONG"))
print("WO insert 3 (mudou):", db_put_campeao_wo("BTCUSDT", "SHORT"))

# RDE
print("RDE insert 1:", db_put_rde("BTCUSDT", True, {"score": 77.1, "dir": "LONG"}))
print("RDE ok:", db_get_rde_ok("BTCUSDT"))
print("RDE insert 2 (igual):", db_put_rde("BTCUSDT", True, {"dir": "LONG", "score": 77.1}))
print("RDE insert 3 (mudou):", db_put_rde("BTCUSDT", False, {"score": 10.0, "dir": "SHORT"}))
print("RDE ok:", db_get_rde_ok("BTCUSDT"))

# POS
print("POS insert 1:", db_put_pos("BTCUSDT", {"pos": "none"}))
print("POS insert 2 (igual):", db_put_pos("BTCUSDT", {"pos": "none"}))
print("POS insert 3 (mudou):", db_put_pos("BTCUSDT", {"pos": "open", "qty": 0.01}))

print("Ult campeoes:", db_get_ult_campeoes(5))
