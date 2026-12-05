# 새 컨셉 릴스(shorts_cute.py) 준비: 목소리·음악 도구. 실패해도 기존 릴스로 대체되므로 에러는 무시.
# 사용: bash tools/cute_setup.sh kr|us
R=${1:-us}
pip install -q edge-tts soundfile mido imageio-ffmpeg onnxruntime==1.23.1 numpy || true
command -v fluidsynth >/dev/null || sudo apt-get install -y -qq fluidsynth fluid-soundfont-gm >/dev/null 2>&1 || true
if [ "$R" = kr ]; then
  ST=$HOME/.supertonic
  if [ ! -f $ST/assets/onnx/vocoder.onnx ] && [ ! -d $ST/assets/onnx ]; then
    git clone -q https://github.com/supertone-oss-archive/supertonic.git $ST && git -C $ST checkout -q 1e9799e964ea4c0dad7cde993b65c3c813a7b373 || true
    pip install -q huggingface_hub || true
    (cd $ST && hf download supertone-oss-archive/supertonic-3 --revision aafc6e32416a594460b32413efc49d7fe4ce6d46 --local-dir assets >/dev/null) || true
  fi
  ls $ST/assets/onnx 2>/dev/null | head -3
fi
