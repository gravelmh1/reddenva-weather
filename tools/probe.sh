# 시험: 마감 브리프 국채 2년·10년 그래프 시안 (게시 안 함) → samples 브랜치 probe/
set -e
sudo apt-get update -qq && sudo apt-get install -y -qq fonts-noto-cjk >/dev/null
pip install -q -r requirements.txt playwright
export CHROME_PATH="$(command -v google-chrome || true)"
mkdir -p /tmp/p
for r in kr us; do
  python brief.py --region $r --kind close --dry-run --force --out /tmp/p/close-$r.jpg 2>&1 | tee /tmp/p/log-$r.txt || true
done
cp /tmp/p/close-*.json /tmp/p/ 2>/dev/null || true
git config user.name "github-actions"; git config user.email "actions@users.noreply.github.com"
git fetch -q origin samples; git checkout -q -f -B samples origin/samples
rm -rf probe && mkdir probe && cp /tmp/p/* probe/ && git add probe && git commit -qm probe && git push -q origin samples
