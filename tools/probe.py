"""자료 출처 확인용 (러너에서만 실행). python tools/probe.py"""
import json, requests
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://m.stock.naver.com/"}
U = [
    "https://api.stock.naver.com/chart/domestic/futures/FUT/minute",
    "https://api.stock.naver.com/chart/domestic/futures/FUT/day?startDateTime=202611200000&endDateTime=202611300000",
    "https://m.stock.naver.com/api/index/FUT/basic",
    "https://m.stock.naver.com/api/index/FUT/integration",
    "https://polling.finance.naver.com/api/realtime/domestic/index/FUT",
    "https://polling.finance.naver.com/api/realtime?query=SERVICE_INDEX:FUT",
    "https://m.stock.naver.com/front-api/futures/nightFutures",
    "https://m.stock.naver.com/api/futures/night/FUT/basic",
    "https://api.stock.naver.com/futures/nightFutures",
    "https://query1.finance.yahoo.com/v8/finance/chart/KORU?range=5d&interval=1d",
]
for u in U:
    try:
        r = requests.get(u, headers=H, timeout=20)
        t = r.text
        if u.endswith("/minute"):
            j = r.json(); print(u, r.status_code, len(j), [x.get("localDateTime") for x in j[:2]], [ (x.get("localDateTime"), x.get("currentPrice")) for x in j[-8:]]); continue
        print(u, r.status_code, t[:700].replace("\n", " "))
    except Exception as e:
        print(u, "ERR", e)
    print("-" * 40)
