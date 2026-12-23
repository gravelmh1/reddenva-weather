# 카드 글꼴(Noto Sans CJK) 설치 — 시간 제한 있음. 사용: bash tools/fonts_setup.sh [추가 apt 패키지…]
# 12/23 한국 13시: 여기 apt가 31분 멈춰 작업 제한 45분에 걸려 취소됨 → 피부 상식 릴스와 미국 AI 지식이 빠짐.
# apt가 느리면 끊고, 그래도 글꼴이 없으면 GitHub에서 바로 받는다.
DIR=/usr/share/fonts/opentype/noto
# timeout은 sudo 안쪽에 — 바깥에 두면 root로 도는 apt를 못 죽여서 잠금이 남음 (cute_setup.sh와 같음)
A="-o DPkg::Lock::Timeout=30 -o Acquire::Retries=2 -o Acquire::http::Timeout=20"
sudo timeout -k 5 60 apt-get $A update -qq >/dev/null 2>&1
sudo timeout -k 5 120 apt-get $A install -y -qq fonts-noto-cjk "$@" >/dev/null 2>&1 || echo "::warning::apt 글꼴 설치가 안 되거나 너무 느림"
for w in Regular Bold; do
  [ -s $DIR/NotoSansCJK-$w.ttc ] && continue
  sudo mkdir -p $DIR
  curl -fsSL --retry 3 --max-time 60 -o /tmp/$w.ttc https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTC/NotoSansCJK-$w.ttc \
    && sudo mv /tmp/$w.ttc $DIR/NotoSansCJK-$w.ttc && echo "GitHub에서 받음: $w"
done
fc-cache -f >/dev/null 2>&1
[ -s $DIR/NotoSansCJK-Bold.ttc ] && [ -s $DIR/NotoSansCJK-Regular.ttc ]
