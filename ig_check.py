"""IG 계정 최근 게시물과 특정 게시물 상태 확인 (ig-check.yml, 읽기만)."""
import os, sys, json, requests
from ig_post import IG_IDS
import publish
region, mid = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
tok = os.environ[f"IG_TOKEN_{region.upper()}"]; B = publish.ig_base(tok); H = {"Authorization": f"Bearer {tok}"}
r = requests.get(f"{B}/{IG_IDS[region]}/media", params={"fields": "id,timestamp,media_type,media_product_type,permalink,caption", "limit": int(os.environ.get("LIMIT") or 8)}, headers=H, timeout=30)
acct = requests.get(f"{B}/{IG_IDS[region]}", params={"fields": "username,followers_count,media_count"}, headers=H, timeout=30)
print("계정:", acct.text[:300])
for m in r.json().get("data", []):
    st = ""
    if os.environ.get("STATS"):
        # 읽기만: 조회수·도달 (0이면 노출이 막힌 것)
        ins = requests.get(f"{B}/{m['id']}/insights", params={"metric": "views,reach,likes,comments,shares"}, headers=H, timeout=30)
        st = " | " + (",".join(f"{d['name']}={d['values'][0]['value']}" for d in ins.json().get("data", [])) if ins.ok else f"insights {ins.status_code} {ins.text[:160]}")
    print(m["timestamp"], m["id"], m.get("media_product_type"), m.get("permalink"), (m.get("caption") or "")[:30].replace("\n", " ") + st)
if mid:
    print("특정:", requests.get(f"{B}/{mid}", params={"fields": "id,timestamp,media_product_type,media_type,permalink,is_shared_to_feed,media_url,thumbnail_url,like_count"}, headers=H, timeout=30).text)
if os.environ.get("PROBE"):
    # 게시 안 함: 그림 컨테이너만 만들어 보고(올리지 않은 컨테이너는 24시간 뒤 사라짐) 서버가 받아 주는지 확인 (12/14 KR 500 장애 진단)
    img = "https://raw.githubusercontent.com/gravelmh1/reddenva-weather/main/out/baby-kr-2026-12-14.jpg"
    r = requests.post(f"{B}/{IG_IDS[region]}/media", data={"image_url": img, "caption": "probe"}, headers=H, timeout=60)
    print("IG 컨테이너 시험:", r.status_code, r.text[:200])
    tt = os.environ.get(f"THREADS_TOKEN_{region.upper()}")
    if tt:
        me = requests.get(f"{publish.TH}/me", params={"fields": "id"}, headers={"Authorization": f"Bearer {tt}"}, timeout=30).json()
        r = requests.post(f"{publish.TH}/{me.get('id')}/threads", data={"media_type": "IMAGE", "image_url": img, "text": "probe"}, headers={"Authorization": f"Bearer {tt}"}, timeout=60)
        print("Threads 컨테이너 시험:", r.status_code, r.text[:200])
