# 시험: 미국 마감 카드 (게시 안 함) → samples 브랜치 probe/
set -e
sudo apt-get update -qq && sudo apt-get install -y -qq fonts-noto-cjk >/dev/null
pip install -q -r requirements.txt playwright
export CHROME_PATH="$(command -v google-chrome || true)"
mkdir -p /tmp/p
python brief.py --region us --kind close --dry-run --force --out /tmp/p/close-us.jpg || true
cp out/close-us-*.json /tmp/p/ 2>/dev/null || true
git config user.name "github-actions"; git config user.email "actions@users.noreply.github.com"
git fetch -q origin samples; git checkout -q -f -B samples origin/samples
rm -rf probe && mkdir probe && cp /tmp/p/* probe/ && git add probe && git commit -qm probe && git push -q origin samples
