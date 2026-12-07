# 새 컨셉 릴스(shorts_cute.py) 준비: 목소리·음악 도구. 실패해도 기존 릴스로 대체되므로 에러는 무시.
# 사용: bash tools/cute_setup.sh kr|us
R=${1:-us}
# 배경음악 도구를 먼저, 시간 제한을 걸어서 (12/7: 여기 apt가 8분 넘게 멈춰 단계 시간 초과 → 남은 apt가 잠금을 쥐고 있어 음악이 빠짐)
command -v fluidsynth >/dev/null || timeout -k 10 240 sudo apt-get -o DPkg::Lock::Timeout=120 -o Acquire::Retries=3 -o Acquire::http::Timeout=30 install -y -qq --no-install-recommends fluidsynth fluid-soundfont-gm >/dev/null 2>&1 || echo "::warning::fluidsynth 설치 안 됨 (렌더 때 다시 시도, 안 되면 내장 신시사이저)"
timeout -k 10 180 pip install -q edge-tts soundfile mido imageio-ffmpeg onnxruntime==1.23.1 numpy || true
if [ "$R" = kr ]; then
  ST=$HOME/.supertonic
  if [ ! -f $ST/assets/onnx/vocoder.onnx ] && [ ! -d $ST/assets/onnx ]; then
    git clone -q https://github.com/supertone-oss-archive/supertonic.git $ST && git -C $ST checkout -q 1e9799e964ea4c0dad7cde993b65c3c813a7b373 || true
    pip install -q huggingface_hub || true
    (cd $ST && hf download supertone-oss-archive/supertonic-3 --revision aafc6e32416a594460b32413efc49d7fe4ce6d46 --local-dir assets >/dev/null) || true
  fi
  ls $ST/assets/onnx 2>/dev/null | head -3
fi
