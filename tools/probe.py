"""자료 출처 확인용 (러너에서만 실행). python tools/probe.py"""
import json, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130 Safari/537.36", "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}
u = "https://symbol-search.tradingview.com/symbol_search/v3/?text=KOSPI%20200&exchange=KRX&search_type=futures&hl=1&lang=en&domain=production"
print(json.dumps(requests.get(u, headers=H, timeout=20).json()["symbols"][0], ensure_ascii=False)[:1500])
cols = ["name", "description", "close", "change", "change_abs", "open", "high", "low", "update_mode", "type", "currency", "expiration"]
for mk in ["futures", "global"]:
    for t in [["KRX:K2I1!"], ["KRX:K2I2!"]]:
        r = requests.post(f"https://scanner.tradingview.com/{mk}/scan", json={"symbols": {"tickers": t}, "columns": cols}, headers=H, timeout=20)
        print(mk, t, r.status_code, r.text[:800])
