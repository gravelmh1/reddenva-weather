"""자료 출처 확인용 (러너에서만 실행). python tools/probe.py"""
import json, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130 Safari/537.36", "Referer": "https://m.stock.naver.com/"}
def show(u, r): print(u, r.status_code, r.text[:600].replace("\n", " ")); print("-" * 30)
for u in ["https://symbol-search.tradingview.com/symbol_search/v3/?text=KOSPI%20200&exchange=KRX&search_type=futures&hl=1&lang=en&domain=production",
          "https://symbol-search.tradingview.com/symbol_search/v3/?text=K200&search_type=futures&lang=en&domain=production"]:
    try: show(u, requests.get(u, headers={**H, "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}, timeout=20))
    except Exception as e: print(u, "ERR", e)
for t in [["KRX:K2001!"], ["KRX:KS2001!"], ["KRX:K200F1!"], ["KRX:KOSPI200F1!"]]:
    try:
        r = requests.post("https://scanner.tradingview.com/futures/scan", json={"symbols": {"tickers": t}, "columns": ["name", "description", "close", "change", "update_mode", "time"]}, headers={**H, "Origin": "https://www.tradingview.com"}, timeout=20)
        show(f"scan {t}", r)
    except Exception as e: print(t, "ERR", e)
for code in ["FUT_N", "NFUT", "FUTN", "KPI200NF", "FUT_NIGHT", "NIGHT_FUT"]:
    u = f"https://polling.finance.naver.com/api/realtime?query=SERVICE_INDEX:{code}"
    try: show(u, requests.get(u, headers=H, timeout=20))
    except Exception as e: print(u, "ERR", e)
D = {**H, "Referer": "https://finance.daum.net/", "Origin": "https://finance.daum.net"}
for u in ["https://finance.daum.net/api/quotes/A101?summary=false", "https://finance.daum.net/api/domestic/futures?type=night", "https://finance.daum.net/api/futures/night",
          "https://finance.daum.net/api/market_index/futures", "https://finance.daum.net/api/domestic/futures"]:
    try: show(u, requests.get(u, headers=D, timeout=20))
    except Exception as e: print(u, "ERR", e)
