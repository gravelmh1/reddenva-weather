"""IG 계정 최근 게시물과 특정 게시물 상태 확인 (ig-check.yml, 읽기만)."""
import os, sys, json, requests
from ig_post import IG_IDS
import publish
region, mid = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
tok = os.environ[f"IG_TOKEN_{region.upper()}"]; B = publish.ig_base(tok); H = {"Authorization": f"Bearer {tok}"}
r = requests.get(f"{B}/{IG_IDS[region]}/media", params={"fields": "id,timestamp,media_type,media_product_type,permalink,caption", "limit": 8}, headers=H, timeout=30)
for m in r.json().get("data", []): print(m["timestamp"], m["id"], m.get("media_product_type"), m.get("permalink"), (m.get("caption") or "")[:30].replace("\n", " "))
if mid:
    print("특정:", requests.get(f"{B}/{mid}", params={"fields": "id,timestamp,media_product_type,media_type,permalink,is_shared_to_feed,media_url,thumbnail_url,like_count"}, headers=H, timeout=30).text)
